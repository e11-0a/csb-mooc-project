from flask import Flask, render_template, session, redirect, url_for, request, Response
import configparser
import extractor
from functools import wraps
import base64
import json
import os

config = configparser.ConfigParser()
config.read('dev.ini')

# A09:2025 Security Logging & Alerting Failures
# logs the secret into the console, logging sensitive information
# fix: remove the line
print("loaded config:", dict(config["main"]))

app = Flask(__name__)

app.secret_key = config["main"]["secret"]

# A05:2025 Injection
# XSS injection
# fix: use jinja's autoescape on all templates
# app.jinja_options["autoescape"] = True

# A02:2025 Security Misconfiguration
# The applications runs in debug mode, this allows potential attacker to see debug information about the server and potentially execute code on it via flask's debugger
# fix: either set the value to false or remove the entire line.
app.debug = True

cache = {}

# CSRF
# this middleware validates requests based on origin
def requireOrigin():
    def originWrapper(f):
        @wraps(f)
        def decorated_f(*args, **kwargs):
            if "Origin" in request.headers:
                if request.headers["origin"] == config["main"]["url"]:
                    return f(*args, **kwargs)
            res = Response(
                f"Non-allowed origin. Someone is potentially trying to use a CSRF attack against you from {request.headers.get("Origin")}")
            res.headers["Content-Type"] = "text/plain"
            res.status_code = 401
            return res
        return decorated_f
    return originWrapper



def requireAdmin():
    def adminWrapper(f):
        @wraps(f)
        def decorated_f(*args, **kwargs):
            if session["settings"] and session["settings"]["isAdmin"]:
                return f(*args, **kwargs)
            res = Response(
                f"you are not an admin")
            res.headers["Content-Type"] = "text/plain"
            res.status_code = 401
            return res
        return decorated_f
    return adminWrapper


@app.before_request
def before_request():
    if "settings" not in session:
        session["settings"] = {
            "favorites": [],
            "isAdmin": False
        }


# A05:2025 Injection
# CSP helps against potential XSS attacks too
# @app.after_request
# def after_request(response):
#     response.headers["Content-Security-Policy"] = "default-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; sandbox allow-forms"
#     return response

@app.route("/")
def main_page():
    return redirect(url_for('sääsivu', city="helsinki"))


@app.route("/sää/<city>")
def sääsivu(city):
    # Not listed on report, but a potential SSRF
    # fix: validate city value to prevent parameter injection to the FMI api

    if city not in cache:
        print("getting new forecast data from FMI for", city)
        cache[city] = extractor.get_weather(place=city)
    forecast = cache[city]

    # A01:2025 Broken Access Control
    # only send relevant parts of session
    # returnlink = base64.b64encode(json.dumps(session["settings"]["favorites"]).encode("utf-8")).decode("utf-8")
    returnlink = base64.b64encode(json.dumps(session["settings"]).encode("utf-8")).decode("utf-8")

    return render_template("main.jinja2", city=city, forecast=forecast, favorites=session["settings"]["favorites"], is_favorite=city in session["settings"]["favorites"], returnlink=returnlink, is_admin=session["settings"]["isAdmin"])


@app.route("/sää/<city>", methods=["POST"])
# Prevent CSRF
# @requireOrigin()
def suosikki(city):
    if city not in session["settings"]["favorites"]:
        print("Saving city to fav", city)
        session["settings"]["favorites"].append(city)
    else:
        del session["settings"]["favorites"][session["settings"]["favorites"].index(city)]

    session.modified = True

    return redirect(url_for("sääsivu", city=city))

@app.route("/load_settings/<data>")
def load_settings(data):
    try:
        # A01:2025 Broken Access Control
        # fix arbitary session write
        # session["settings"]["favorites"] = json.loads(base64.b64decode(data))
        session["settings"] = json.loads(base64.b64decode(data).decode("utf-8"))
        session.modified = True
    except Exception as e:
        print("something broke", e)

    return redirect(url_for("main_page"))


@app.route("/admin/")
@requireAdmin()
def admin():
    return render_template("admin.jinja2", cache=cache)

@app.route("/admin/<action>", methods=["POST"])
# Prevent CSRF
# @requireOrigin()
@requireAdmin()
def admin_action(action):
    global cache
    if action == "kill-server":
        # wsgi is weird
        os.kill(os.getpid(), 9)
    elif action == "clean-cache":
        cache = {}
    return redirect(url_for('admin'))


if __name__ == "__main__":
    app.run()
