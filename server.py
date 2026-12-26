"""Each caption is an independent HTTPS event. The browser runs up to three."""
import os
from pathlib import Path
from time import perf_counter
from flask import Flask, request, render_template
from werkzeug.utils import secure_filename
from copydesk import top
from ledger import Memory, analyse
from press import publish, read

SELECT = {"words":50, "starts":30, "lengths":None}
LIMIT = 256 * 1024


def storage():
    if os.getenv("CUT_STORE"):
        from azure_store import Newsroom
        return Newsroom(os.environ["CUT_STORE"], os.environ["CUT_ID"])
    return Memory()


def site(store):
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=LIMIT+16384, MAX_FORM_PARTS=8)

    @app.after_request
    def protect(r):
        r.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",
                          "Content-Security-Policy":"default-src 'self'; frame-ancestors 'none'; "
                          "object-src 'none'; base-uri 'none'"})
        return r

    @app.errorhandler(413)
    def oversized(_):
        return {"error":"Maximum caption file size is 256 KiB."}, 413

    @app.errorhandler(TimeoutError)
    def busy(err):
        return {"error":str(err)}, 409

    @app.get("/")
    @app.get("/edition")
    def desk():
        return render_template("desk.html", edition=request.path=="/edition")

    @app.get("/examples")
    def examples():
        return {p.name:p.read_text(encoding="utf-8") for p in
                sorted((Path(app.root_path)/"examples").glob("*.txt"))}

    @app.get("/status")
    def status():
        return dict(store=type(store).__name__, version=os.getenv("CUT_VERSION","local"),
                    interval=os.getenv("CUT_TIMER","local"))

    @app.post("/api/proof")
    def proof():
        tick = perf_counter()
        selected = set(request.form.getlist("check"))
        items = request.files.getlist("caption")
        if not selected or selected.difference(SELECT) or len(items) != 1:
            return {"error":"Send one caption and one or more valid checks."}, 400
        f = items[0]
        name = secure_filename(f.filename or "")[:120]
        if not name.lower().endswith(".txt"):
            return {"error":"Choose a .txt file."}, 400
        data = f.stream.read(LIMIT+1)
        if len(data)>LIMIT:
            return oversized(None)
        try:
            key, reused, result = analyse(store, name, data)
        except ValueError:
            return {"error":"Use UTF-8 text with words of at most 96 characters and a compact vocabulary."}, 422
        output = {k:top(result[k],SELECT[k]) if SELECT[k] else result[k] for k in selected}
        return dict(name=name, key=key, cached=reused, results=output,
                    words=result["count"], sentences=result["phrases"], lines=result["lines"],
                    ms=round(1000*(perf_counter()-tick),2))

    @app.get("/api/edition")
    def report():
        try:
            return read(store)
        except Exception as problem:
            import traceback
            trace = traceback.extract_tb(problem.__traceback__)
            points = [x.name+"."+str(x.lineno) for x in trace
                      if Path(x.filename).name in ("press.py","azure_store.py")]
            return {"error":"Edition temporarily unavailable.",
                    "stage":points,"condition":type(problem).__name__},503

    @app.post("/api/edition")
    def manual():
        if not request.is_json or request.get_json(silent=True) != {"issue":True}:
            return {"error":"Use the edition control."},400
        return dict(added=publish(store, "Manual"))

    return app


if __name__ == "__main__":
    from threading import Thread, Event
    local = Memory()

    def scheduled():
        while not Event().wait(max(10,int(os.getenv("CUT_SECONDS","28800")))):
            publish(local, "Local timer")

    Thread(target=scheduled,daemon=True).start()
    site(local).run(port=5056,threaded=True)
