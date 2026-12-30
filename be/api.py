import csv
import io
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from flask import jsonify, request

# from flask_pydantic import validate
from flask_cors import CORS
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    get_jwt_identity,
    jwt_required,
    set_access_cookies,
    unset_jwt_cookies,
)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_openapi3 import Info, OpenAPI
from google.auth.transport import requests
from google.oauth2 import id_token
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .database import db
from .models import Book, PracDir, Practice, User, Word, utcnow
from .schemas import (
    BookPath,
    BookResp,
    BookSchema,
    CreateWordReq,
    ExportResp,
    GglAuthReq,
    GglAuthResp,
    ImportCsvReq,
    ImportCsvResp,
    LangsSchema,
    ListBooksResp,
    ListWordsResp,
    MessageResp,
    PatchWordReq,
    PracticeSchema,
    SyncBookReq,
    SyncBookResp,
    WordPath,
    WordResp,
    WordSchema,
    WriteBookReq,
)

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv()

info = Info(title="vb2 server", version="0.0.1")
app = OpenAPI(__name__, info=info)

if os.getenv("TESTING"):
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"echo": False}
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = (
        f"sqlite:///{os.path.join(basedir, 'db.db')}"
    )
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"echo": True}

app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(days=14)
app.config["JWT_TOKEN_LOCATION"] = ["cookies"]
app.config["JWT_COOKIE_CSRF_PROTECT"] = True
app.config["JWT_COOKIE_SAMESITE"] = "Lax"

if os.getenv("PYTHONANYWHERE_SITE"):
    app.config["JWT_COOKIE_SECURE"] = True  # https only
else:
    app.config["JWT_COOKIE_SECURE"] = False

origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
CORS(app, origins=origins)
# CORS(app, origins=["http://localhost:5173"])


def client_ip() -> str:  # for PythonAnywhere
    return request.headers.get("X-Real-IP", get_remote_address())


limiter = Limiter(
    key_func=client_ip,
    app=app,
    default_limits=[],
)

jwt = JWTManager(app)
db.init_app(app)

if __name__ == "__main__":
    with app.app_context():
        db.create_all()


@app.post("/api/auth/ggl", responses={200: GglAuthResp, 401: MessageResp})
@limiter.limit("10 per minute")
def auth_ggl(body: GglAuthReq):
    try:
        id_info = id_token.verify_oauth2_token(
            body.token, requests.Request(), os.getenv("GGL_CLIENT_ID")
        )
    except ValueError:
        return {"message": "Invalid Google token"}, 401
    user = db.session.execute(
        select(User).where(User.sub == id_info["sub"])
    ).scalar_one_or_none()
    if not user:
        user = User(
            sub=id_info["sub"], email=id_info.get("email"), name=id_info.get("name")
        )
        db.session.add(user)
        db.session.commit()
    atoken = create_access_token(identity=str(user.id))
    resp_body = GglAuthResp.model_validate(
        {
            "user_id": user.id,
            "email": user.email,
            "name": user.name,
        }
    ).model_dump(mode="json")
    resp = jsonify(resp_body)
    set_access_cookies(resp, atoken)
    return resp  # 200 is assumed


@app.post("/api/logout", responses={200: None})
@limiter.limit("10 per minute")
def logout():
    resp = jsonify(None)
    unset_jwt_cookies(resp)
    return resp  # 200 is assumed


@app.get("/api/books", responses={200: ListBooksResp})
@jwt_required()
def list_books() -> dict[str, ListBooksResp]:
    user_id = int(get_jwt_identity())
    books = (
        db.session.execute(select(Book).where(Book.user_id == user_id)).scalars().all()
    )
    return ListBooksResp.model_validate({"books": books}).model_dump(mode="json")


MAX_WORDS = 1000


@app.post(
    "/api/books/<int:id>/words",
    responses={200: WordResp, 403: MessageResp, 404: MessageResp},
)
@jwt_required()
def create_word(path: BookPath, body: CreateWordReq) -> tuple[dict[str, str], int]:
    user_id = int(get_jwt_identity())
    b = db.session.execute(
        select(Book).where(Book.id == path.id, Book.user_id == user_id)
    ).scalar_one_or_none()
    if not b:
        return {"message": "Book not found"}, 404
    word_count = (
        db.session.scalar(
            select(func.count()).select_from(Word).where(Word.book_id == path.id)
        )
        or 0
    )
    if word_count >= MAX_WORDS:
        return {"message": f"Too many words - already have {word_count} words"}, 403
    w = Word(
        word=body.word, definition=body.definition, sample=body.sample, book_id=path.id
    )
    db.session.add(w)
    db.session.commit()
    w.book.last_edited = w.last_edited
    db.session.commit()
    return WordResp.model_validate({"word": w}).model_dump(mode="json"), 200


@app.patch(
    "/api/books/<int:bid>/words/<int:wid>", responses={200: WordResp, 404: MessageResp}
)
@jwt_required()
def edit_word(path: WordPath, body: PatchWordReq) -> tuple[dict[str, str], int]:
    user_id = int(get_jwt_identity())
    w = db.session.execute(
        select(Word)
        .join(Book)
        .where(Word.id == path.wid, Book.id == path.bid, Book.user_id == user_id)
    ).scalar_one_or_none()
    if not w:
        return {"message": "Word not found"}, 404
    if body.word is not None:
        w.word = body.word
    if body.definition is not None:
        w.definition = body.definition
    if body.sample is not None:
        w.sample = body.sample
    w.last_edited = datetime.now(UTC)
    w.book.last_edited = w.last_edited
    db.session.commit()
    return WordResp.model_validate({"word": w}).model_dump(mode="json"), 200


@app.delete(
    "/api/books/<int:bid>/words/<int:wid>", responses={200: None, 404: MessageResp}
)
@jwt_required()
def delete_word(path: WordPath) -> tuple[dict[str, str], int]:
    user_id = int(get_jwt_identity())
    w = db.session.execute(
        select(Word)
        .options(selectinload(Word.practices))
        .join(Book)
        .where(Word.id == path.wid, Book.id == path.bid, Book.user_id == user_id)
    ).scalar_one_or_none()
    if not w:
        return {"message": "Word not found"}, 404
    db.session.delete(w)
    w.book.last_edited = datetime.now(UTC)
    db.session.commit()
    return {"message": f"Deleted word id={path.wid} and associated practices"}, 200


MAX_BOOKS = 20


@app.post("/api/books", responses={200: BookResp, 403: MessageResp})
@jwt_required()
def create_book(
    body: WriteBookReq,
) -> tuple[dict[str, object], int] | tuple[dict[str, str], int]:
    user_id = int(get_jwt_identity())
    book_count = (
        db.session.scalar(
            select(func.count()).select_from(Book).where(Book.user_id == user_id)
        )
        or 0
    )
    if book_count >= MAX_BOOKS:
        return {"message": f"Too many books - already have {book_count} books"}, 403
    b = Book(
        name=body.name,
        user_id=user_id,
        langrate_word=(
            body.langrate_word.to_langrate() if body.langrate_word else None
        ),
        langrate_def=(body.langrate_def.to_langrate() if body.langrate_def else None),
    )
    db.session.add(b)
    db.session.commit()
    return BookResp.model_validate({"book": b}).model_dump(mode="json"), 200


@app.patch("/api/books/<int:id>", responses={200: BookResp, 404: MessageResp})
@jwt_required()
def edit_book(path: BookPath, body: WriteBookReq) -> tuple[dict[str, object], int]:
    user_id = int(get_jwt_identity())
    b = db.session.execute(
        select(Book).where(Book.id == path.id, Book.user_id == user_id)
    ).scalar_one_or_none()
    if not b:
        return {"message": "Book not found"}, 404
    b.name = body.name
    if "langrate_word" in body.model_fields_set:
        b.langrate_word = (
            body.langrate_word.to_langrate() if body.langrate_word else None
        )
    if "langrate_def" in body.model_fields_set:
        b.langrate_def = body.langrate_def.to_langrate() if body.langrate_def else None
    b.last_edited = datetime.now(UTC)
    db.session.commit()
    return BookResp.model_validate({"book": b}).model_dump(mode="json"), 200


@app.delete(
    "/api/books/<int:id>", responses={200: None, 400: MessageResp, 404: MessageResp}
)
@jwt_required()
def delete_book(path: BookPath):
    user_id = int(get_jwt_identity())
    b = db.session.execute(
        select(Book)
        .options(selectinload(Book.words))
        .where(Book.id == path.id, Book.user_id == user_id)
    ).scalar_one_or_none()
    if not b:
        return {"message": "Book not found"}, 404
    # if b.words:
    # return {"message": "Book not empty"}, 400
    db.session.delete(b)
    db.session.commit()
    return {"message": f"Deleted book id={path.id}"}, 200


@app.get("/api/books/<int:id>/words", responses={200: ListWordsResp, 404: MessageResp})
@jwt_required()
def list_book_words(path: BookPath) -> tuple[dict[str, str], int]:
    user_id = int(get_jwt_identity())
    book = db.session.execute(
        select(Book).where(Book.user_id == user_id, Book.id == path.id)
    ).scalar_one_or_none()
    if not book:
        return {"message": "Book not found"}, 404
    words = (
        db.session.execute(select(Word).where(Word.book_id == path.id)).scalars().all()
    )
    return ListWordsResp.model_validate({"words": words}).model_dump(mode="json"), 200


@app.put("/api/langs", responses={200: LangsSchema, 404: MessageResp})
@jwt_required()
def put_langs(
    body: LangsSchema,
):
    user_id = int(get_jwt_identity())
    user = db.session.execute(
        select(User).where(User.id == user_id)
    ).scalar_one_or_none()
    if not user:
        return {"message": f"User not found (id={user_id})"}, 404
    # validation of LangsSchema has been done before coming to put_langs()
    user.langs = body.model_dump()["langs"]
    db.session.commit()
    return {"langs": user.langs}, 200


@app.get("/api/langs", responses={200: LangsSchema, 404: MessageResp})
@jwt_required()
def get_langs():
    user_id = int(get_jwt_identity())
    user = db.session.execute(
        select(User).where(User.id == user_id)
    ).scalar_one_or_none()
    if not user:
        return {"message": f"User not found (id={user_id})"}, 404
    # don't validate LangsSchema on GET
    return {"langs": user.langs or []}, 200


@app.post(
    "/api/importcsv/<int:id>",
    responses={
        200: ImportCsvResp,
        400: MessageResp,
        404: MessageResp,
        413: MessageResp,
    },
)
@jwt_required()
def import_csv(path: BookPath, form: ImportCsvReq):
    user_id = int(get_jwt_identity())
    new_book = False
    book = db.session.execute(
        select(Book).where(Book.user_id == user_id, Book.id == path.id)
    ).scalar_one_or_none()
    if not book:
        new_book = True
        # return {"message": "Book not found"}, 404

    file = request.files["file"]
    if request.content_length and request.content_length >= 1048576:  # 1MB
        return {"message": "File too big"}, 413
    text_data = file.stream.read().decode("utf-8-sig")

    try:
        dialect = csv.Sniffer().sniff(text_data[:2048], delimiters=",;\t")
    except csv.Error:
        return {"message": "File not recognized"}, 400

    stream = io.StringIO(text_data)
    reader = csv.reader(stream, dialect=dialect)

    if new_book:
        filename = file.filename if file.filename else "New_File"
        filename = Path(filename).stem
        book = db.session.execute(
            select(Book).where(Book.name == filename, Book.user_id == user_id)
        ).scalar_one_or_none()
        if not book:
            book = Book(name=filename, user_id=user_id)
            db.session.add(book)
            db.session.commit()

    assert book is not None
    word_count = (
        db.session.scalar(
            select(func.count()).select_from(Word).where(Word.book_id == book.id)
        )
        or 0
    )

    errors = []
    added = skipped = failed = 0
    for row in reader:
        if word_count >= MAX_WORDS:
            break
        if len(row) == 0:  # blank line?
            # failed += 1
            # errors.append((reader.line_num, "UNKNOWN"))
            continue
        rw = row[0].strip()
        rw_lower = rw.lower()
        if len(row) > 3 or len(row) < 2 or not rw:
            failed += 1
            errors.append((reader.line_num, rw[:16]))
            continue

        word = db.session.execute(
            select(Word).where(
                Word.book_id == book.id, func.lower(Word.word) == rw_lower
            )
        ).scalar_one_or_none()
        if word:
            skipped += 1
            continue

        added += 1
        word_count += 1
        w = Word(
            word=rw[:64],
            definition=row[1][:256],
            sample=row[2][:256] if len(row) > 2 else "",
            book_id=book.id,
        )
        db.session.add(w)
    db.session.commit()
    imprt = ImportCsvResp.model_validate(
        {"added": added, "skipped": skipped, "failed": failed, "errors": errors}
    )
    return imprt.model_dump(mode="json"), 200


@app.post("/api/import", responses={200: None, 400: MessageResp})
@jwt_required()
def import_all(body: ExportResp):
    user_id = int(get_jwt_identity())
    bookid_map: dict[int, int] = {}
    for ib in body.books:
        sb = db.session.execute(
            select(Book).where(Book.user_id == user_id, Book.name == ib.name)
        ).scalar_one_or_none()
        if sb:
            bookid_map[ib.id] = sb.id
            edited = ib.last_edited.astimezone(UTC).replace(tzinfo=None)
            sb.last_edited = max(sb.last_edited, edited)
            if ib.wd_last_practiced:
                wd_practiced = ib.wd_last_practiced.astimezone(UTC).replace(tzinfo=None)
                if not sb.wd_last_practiced or sb.wd_last_practiced < wd_practiced:
                    sb.wd_last_practiced = wd_practiced
            if ib.dw_last_practiced:
                dw_practiced = ib.dw_last_practiced.astimezone(UTC).replace(tzinfo=None)
                if not sb.dw_last_practiced or sb.dw_last_practiced < dw_practiced:
                    sb.dw_last_practiced = dw_practiced
        else:
            b = Book(name=ib.name, user_id=user_id)
            db.session.add(b)
            b.last_edited = ib.last_edited.astimezone(UTC).replace(tzinfo=None)
            if ib.dw_last_practiced:
                b.dw_last_practiced = ib.dw_last_practiced.astimezone(UTC).replace(
                    tzinfo=None
                )
            if ib.wd_last_practiced:
                b.wd_last_practiced = ib.wd_last_practiced.astimezone(UTC).replace(
                    tzinfo=None
                )
            db.session.commit()
            bookid_map[ib.id] = b.id
    # word_list = [w.word for w in body.words]
    wordid_map: dict[int, int] = {}
    for iw in body.words:
        sw = db.session.execute(
            select(Word).where(
                Word.book_id == bookid_map[iw.book_id], Word.word == iw.word
            )
        ).scalar_one_or_none()
        edited = iw.last_edited.astimezone(UTC).replace(tzinfo=None)
        if sw:
            wordid_map[iw.id] = sw.id
            if sw.last_edited < edited:
                sw.last_edited = edited
                sw.definition = iw.definition
                if iw.sample:
                    sw.sample = iw.sample
        else:
            w = Word(
                word=iw.word,
                definition=iw.definition,
                sample=iw.sample if iw.sample else "",
                book_id=bookid_map[iw.book_id],
            )
            db.session.add(w)
            w.last_edited = edited
            db.session.commit()
            wordid_map[iw.id] = w.id
    for ip in body.practices:
        sp = db.session.execute(
            select(Practice).where(
                Practice.word_id == wordid_map[ip.word_id],
                Practice.direction == ip.direction,
            )
        ).scalar_one_or_none()
        edited = ip.last_edited.astimezone(UTC).replace(tzinfo=None)
        practiced = None
        if ip.last_practiced:
            practiced = ip.last_practiced.astimezone(UTC).replace(tzinfo=None)
        if sp:
            sp.last_edited = max(sp.last_edited, edited)
            if practiced and (not sp.last_practiced or sp.last_practiced < practiced):
                sp.last_practiced = practiced
                sp.due_dates = ip.due_dates
                sp.due_counter = ip.due_counter
                sp.status = ip.status
        else:
            p = Practice(
                direction=ip.direction,
                last_edited=edited,
                user_id=user_id,
                word_id=wordid_map[ip.word_id],
                last_practiced=practiced,
                due_dates=ip.due_dates,
                due_counter=ip.due_counter,
                status=ip.status,
            )
            db.session.add(p)
    db.session.commit()
    return "", 200


@app.get("/api/export", responses={200: ExportResp, 404: MessageResp})
@jwt_required()
def export_all():
    user_id = int(get_jwt_identity())
    books = (
        db.session.execute(select(Book).where(Book.user_id == user_id)).scalars().all()
    )
    if not books:
        return {"message": "No books found"}, 404
    book_ids = [b.id for b in books]
    words = (
        db.session.execute(select(Word).where(Word.book_id.in_(book_ids)))
        .scalars()
        .all()
    )
    if not words:
        return {"message": "No words found"}, 404
    word_ids = [w.id for w in words]
    pracs = (
        db.session.execute(select(Practice).where(Practice.word_id.in_(word_ids)))
        .scalars()
        .all()
    )
    exprt = ExportResp.model_validate(
        {"books": books, "words": words, "practices": pracs}
    )
    return exprt.model_dump(mode="json"), 200


@app.post("/api/sync/<int:id>", responses={200: SyncBookResp, 404: MessageResp})
@jwt_required()
def sync_book(path: BookPath, body: SyncBookReq) -> tuple[dict[str, str], int]:
    # send back only diffs after client-provided server_cursor
    # if server_cursor is not provided, send all
    user_id = int(get_jwt_identity())
    srv_now = utcnow()
    prev_cursor = None
    if body.server_cursor:
        try:
            prev_cursor = datetime.fromisoformat(body.server_cursor)
        except ValueError:
            pass
        if prev_cursor and prev_cursor > srv_now:
            prev_cursor = None
    book = db.session.execute(
        select(Book).where(Book.user_id == user_id, Book.id == path.id)
    ).scalar_one_or_none()
    if not book:
        return {"message": "Book not found"}, 404

    sword_ids = set(
        db.session.execute(select(Word.id).where(Word.book_id == path.id)).scalars()
    )
    spracs_dic = {
        (p.word_id, p.direction): p
        for p in db.session.execute(
            select(Practice)
            .join(Word)
            .where(Word.book_id == path.id, Practice.user_id == user_id)
        ).scalars()
    }

    # reconciliation
    wd_last_practiced = None
    dw_last_practiced = None
    accepted_pracs: set[tuple[int, str]] = set()
    for cp in body.practices:
        if cp.user_id != user_id or cp.word_id not in sword_ids:
            continue
        cp.last_edited = cp.last_edited.astimezone(UTC).replace(tzinfo=None)
        if cp.last_practiced:
            cp.last_practiced = cp.last_practiced.astimezone(UTC).replace(tzinfo=None)
        sp = spracs_dic.get((cp.word_id, cp.direction))
        if not sp:
            sp = Practice(
                direction=cp.direction,
                last_practiced=cp.last_practiced,
                last_edited=cp.last_edited,
                user_id=cp.user_id,
                word_id=cp.word_id,
                status=cp.status,
                due_dates=cp.due_dates,
                due_counter=cp.due_counter,
            )
            db.session.add(sp)
            spracs_dic[(sp.word_id, sp.direction)] = sp
            accepted_pracs.add((sp.word_id, sp.direction))
            if cp.direction == PracDir.WD:
                if not wd_last_practiced or (
                    cp.last_practiced and (cp.last_practiced > wd_last_practiced)
                ):
                    wd_last_practiced = cp.last_practiced
            else:
                if not dw_last_practiced or (
                    cp.last_practiced and (cp.last_practiced > dw_last_practiced)
                ):
                    dw_last_practiced = cp.last_practiced
        else:
            if cp.last_edited > sp.last_edited or (
                cp.status == "learning" and sp.status == "new"
            ):
                sp.last_practiced = cp.last_practiced
                sp.last_edited = cp.last_edited
                sp.status = cp.status
                sp.due_dates = cp.due_dates
                sp.due_counter = cp.due_counter
                db.session.add(sp)
                accepted_pracs.add((sp.word_id, sp.direction))
                if cp.direction == PracDir.WD:
                    if not wd_last_practiced or (
                        cp.last_practiced and (cp.last_practiced > wd_last_practiced)
                    ):
                        wd_last_practiced = cp.last_practiced
                else:
                    if not dw_last_practiced or (
                        cp.last_practiced and (cp.last_practiced > dw_last_practiced)
                    ):
                        dw_last_practiced = cp.last_practiced
    if wd_last_practiced and (
        not book.wd_last_practiced or wd_last_practiced > book.wd_last_practiced
    ):
        book.wd_last_practiced = wd_last_practiced
    if dw_last_practiced and (
        not book.dw_last_practiced or dw_last_practiced > book.dw_last_practiced
    ):
        book.dw_last_practiced = dw_last_practiced
    # no need to update b.last_updated
    db.session.commit()

    if prev_cursor:
        words = (
            db.session.execute(
                select(Word).where(
                    Word.book_id == path.id,
                    Word.server_updated >= prev_cursor - timedelta(minutes=1),
                )
            )
            .scalars()
            .all()
        )
        practices = (
            db.session.execute(
                select(Practice)
                .join(Word)
                .where(
                    Word.book_id == path.id,
                    Practice.user_id == user_id,
                    Practice.server_updated >= prev_cursor - timedelta(minutes=1),
                )
            )
            .scalars()
            .all()
        )
    else:
        words = (
            db.session.execute(select(Word).where(Word.book_id == path.id))
            .scalars()
            .all()
        )
        practices = (
            db.session.execute(
                select(Practice)
                .join(Word)
                .where(Word.book_id == path.id, Practice.user_id == user_id)
            )
            .scalars()
            .all()
        )
    b = BookSchema.model_validate(book)
    words = [WordSchema.model_validate(w) for w in words]
    practices = [
        PracticeSchema.model_validate(p)
        for p in practices
        if not prev_cursor or (p.word_id, p.direction) not in accepted_pracs
    ]

    return (
        SyncBookResp(
            book=b,
            words=words,
            practices=practices,
            word_ids=list(sword_ids),
            server_cursor=str(srv_now),
        ).model_dump(mode="json"),
        200,
    )


# ---------------------------------------------------------------------------
# Serve the built Vue frontend (production only)
# ---------------------------------------------------------------------------
import os as _os

from flask import send_from_directory

if _os.environ.get("SERVE_FRONTEND") == "1":
    FRONTEND_DIST = _os.path.join(
        _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),
        "fe",
        "dist",
    )

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_frontend(path):
        full = _os.path.join(FRONTEND_DIST, path)
        if path and _os.path.exists(full):
            return send_from_directory(FRONTEND_DIST, path)
        return send_from_directory(FRONTEND_DIST, "index.html")
