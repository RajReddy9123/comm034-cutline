import azure.functions as func
from server import site, storage
from press import publish

store = storage()
adapter = func.WsgiMiddleware(site(store).wsgi_app)
app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)


@app.route(route="{*path}", methods=["GET","POST"])
def desk_http(req: func.HttpRequest, context: func.Context):
    return adapter.handle(req, context)


@app.timer_trigger(arg_name="alarm", schedule="%CUT_TIMER%", use_monitor=True)
def issue_timer(alarm: func.TimerRequest):
    publish(store, "Azure timer")
