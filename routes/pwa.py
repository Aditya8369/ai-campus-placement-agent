"""
Root-level routes for the Progressive Web App files (#471, #931).

The manifest, service worker and offline page have to be reachable at the site
root, without a login redirect: browsers refuse to register a service worker
whose script request is redirected.
"""

from flask import Blueprint, current_app, render_template, send_from_directory

pwa_bp = Blueprint("pwa", __name__)

# Endpoint names that the login guard must never redirect.
PWA_ENDPOINTS = frozenset({"manifest", "service_worker", "offline"})


def _send_static_file(filename: str, mimetype: str):
    return send_from_directory(
        current_app.static_folder, filename, mimetype=mimetype
    )


@pwa_bp.route("/manifest.json", methods=["GET"])
def manifest():
    """Serve the Web App Manifest for PWA installability."""
    return _send_static_file("manifest.json", "application/manifest+json")


@pwa_bp.route("/sw.js", methods=["GET"])
def service_worker():
    """Serve the service worker script with root scope permission."""
    response = _send_static_file("sw.js", "application/javascript")
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


@pwa_bp.route("/offline", methods=["GET"])
def offline():
    """Serve the fallback page shown while disconnected."""
    return render_template("offline.html")
