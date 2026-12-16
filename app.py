"""The website: routes, pages and error messages. The model work is in detector.py."""
import base64
import io
import os

from flask import Flask, jsonify, render_template, request

from detector import BadImage, Detector, open_picture

MAX_MB = 10

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024
detector = Detector()  # loaded once, when the app starts

HEADLINES = {"FAKE": "Looks AI-made", "REAL": "Looks real", "UNSURE": "Too close to call"}


def read_upload():
    upload = request.files.get("picture")
    if upload is None or not upload.filename:
        raise BadImage("No picture was chosen. Choose one first.")
    return open_picture(upload.read())


def as_data_url(picture, kind):
    """Pictures go straight into the page, so nothing is saved on the server."""
    buffer = io.BytesIO()
    picture.save(buffer, kind, quality=85)
    return f"data:image/{kind.lower()};base64," + base64.b64encode(buffer.getvalue()).decode()


def wants_json():
    return request.path.startswith("/api/")


@app.context_processor
def page_values():
    return {"config": detector.config, "max_mb": MAX_MB}


@app.get("/")
def home():
    return render_template("home.html")


@app.post("/check")
def check_page():
    picture = read_upload()
    result = detector.check(picture)
    preview = picture.copy()
    preview.thumbnail((720, 720))
    return render_template(
        "result.html",
        result=result,
        headline=HEADLINES[result["verdict"]],
        preview=as_data_url(preview, "PNG" if max(preview.size) <= 64 else "JPEG"),
        small=as_data_url(result["small"], "PNG"),
    )


@app.post("/api/check")
def check_api():
    result = detector.check(read_upload())
    result.pop("small")
    return jsonify(result)


@app.get("/health")
def health():
    return jsonify(status="ok")


def problem(message, status):
    if wants_json():
        return jsonify(error=message), status
    return render_template("home.html", message=message), status


@app.errorhandler(BadImage)
def bad_image(error):
    return problem(str(error), 400)


@app.errorhandler(413)
def too_large(_):
    return problem(f"That file is over {MAX_MB} MB. Choose a smaller one.", 413)


@app.errorhandler(404)
def not_found(_):
    return problem("That page does not exist. You can check a picture here.", 404)


@app.errorhandler(405)
def wrong_method(_):
    return problem("Choose a picture here to check it.", 405)


@app.errorhandler(500)
def broken(_):
    return problem("Something went wrong in the app. Try another picture.", 500)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))
