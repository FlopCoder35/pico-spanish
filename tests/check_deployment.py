"""Check your own Pico deployment using the public demo. Does not need an API key."""

import argparse
from urllib.parse import urlsplit

import requests


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check(origin):
    url = urlsplit(origin)
    local = url.hostname in {"localhost", "127.0.0.1", "::1"}
    require(
        url.hostname
        and (url.scheme == "https" or (local and url.scheme == "http"))
        and not url.username
        and not url.password
        and url.path in ("", "/")
        and not url.query
        and not url.fragment,
        "Use the app's HTTPS root URL, or HTTP on localhost.",
    )
    base = origin.rstrip("/")
    with requests.Session() as client:

        def request(path, data=None):
            headers = {}
            if data is not None:
                headers = {"X-CSRFToken": client.cookies["csrftoken"], "Origin": base}
            response = client.request(
                "GET" if data is None else "POST",
                base + path,
                headers=headers,
                json=data,
                timeout=(12, 120),
                allow_redirects=False,
            )
            require(
                response.status_code == 200,
                f"{path} returned HTTP {response.status_code}",
            )
            return response

        require(request("/health/").json().get("ok"), "Health check failed")
        page = request("/")
        require(
            "Pico" in page.text and "csrftoken" in client.cookies,
            "Missing Pico home page or CSRF cookie",
        )
        require(
            request("/static/study.webp")
            .headers.get("Content-Type", "")
            .startswith("image/"),
            "Missing artwork",
        )
        print("OK   Home, health, assets and CSRF")
        state = request(
            "/api/login/",
            {"username": "demo", "password": "HolaPico!", "zone": "Asia/Kolkata"},
        ).json()
        require(
            state["demo"] and len(state["due"]) == 1 and state["hearts"] == 4,
            "Demo seed missing",
        )
        if url.scheme == "https":
            require(
                any(c.name == "sessionid" and c.secure for c in client.cookies),
                "Secure session cookie missing",
            )
        run = request("/api/runs/", {"lesson": "review"}).json()
        grade = request(
            f"/api/runs/{run['id']}/answer/", {"position": 0, "answer": "Buenos días"}
        ).json()
        require(grade["right"] and grade["earned"] == 2, "Unexpected review grade")
        state = request("/api/session/").json()
        require(
            state["xp"] == 22 and state["hearts"] == 5 and not state["due"],
            "Review progress was not saved",
        )
        print("OK   Login, review, XP, hearts and persistence")
        result = request("/api/coach/", {"query": "I want a latte"}).json()
        require(
            result["source"] == "MiniLM"
            and result["results"]
            and "café" in result["results"][0]["es"],
            "AI Coach did not return the expected neural match",
        )
        request("/api/logout/", {})
        require(request("/api/session/").json() == {}, "Logout failed")
        print("OK   MiniLM result and logout")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Your Pico service URL")
    try:
        check(parser.parse_args().url)
    except (requests.RequestException, RuntimeError, ValueError, KeyError) as exc:
        parser.exit(1, f"Check failed. {exc}\n")
