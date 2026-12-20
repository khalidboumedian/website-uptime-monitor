from flask import Flask, render_template, request, redirect, url_for
import checker
import database

app = Flask(__name__)
database.init_table()


@app.route("/", methods=["GET"])
def index():
    results = database.get_all_results()
    return render_template("index.html", results=results)


@app.route("/check", methods=["POST"])
def check_url():
    url = request.form.get("url", "").strip()
    if url:
        result = checker.check_website(url)
        database.save_result(result)
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)