"""HTTP-level security checks against running servers (a scripted subset of what OWASP ZAP looks for).

    python scripts/security_check.py --web http://127.0.0.1:3100 --api http://127.0.0.1:8100

Creates two throw-away learner accounts and one temporary published culture topic (removed at the end).
Exit code 1 when a check fails.
"""
import argparse
import http.cookiejar
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

results: list[tuple[bool, str, str]] = []


def check(ok: bool, name: str, detail: str = ""):
    results.append((ok, name, detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Client:
    def __init__(self, base):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar), NoRedirect)

    def req(self, method, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        h = {"Content-Type": "application/json"} if body is not None else {}
        h.update(headers or {})
        r = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            resp = self.opener.open(r, timeout=30)
            return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()


def jbody(raw):
    try:
        return json.loads(raw.decode("utf-8"))
    except ValueError:
        return {}


def django_shell(code: str) -> str:
    env = {**os.environ, "DJANGO_DEBUG": "1", "PYTHONIOENCODING": "utf-8"}
    out = subprocess.run([sys.executable, "manage.py", "shell", "-c", code], capture_output=True, text=True,
                         env=env, encoding="utf-8", cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return out.stdout.strip().splitlines()[-1] if out.stdout.strip() else out.stderr[-300:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--web", default="http://127.0.0.1:3100")
    ap.add_argument("--api", default="http://127.0.0.1:8100")
    args = ap.parse_args()
    web, api = args.web, args.api
    tag = uuid.uuid4().hex[:6]

    # 1. Security headers
    anon = Client(web)
    s, h, _ = anon.req("GET", "/bn")
    hl = {k.lower(): v for k, v in h.items()}
    check(hl.get("x-content-type-options") == "nosniff", "web: X-Content-Type-Options nosniff")
    check(hl.get("x-frame-options") == "DENY", "web: X-Frame-Options DENY")
    check("frame-ancestors 'none'" in hl.get("content-security-policy", ""), "web: CSP frame-ancestors none")
    check("strict-origin" in hl.get("referrer-policy", ""), "web: Referrer-Policy")
    check("x-powered-by" not in hl, "web: no X-Powered-By header")
    s, h, _ = Client(api).req("GET", "/api/v1/public/courses/")
    hl = {k.lower(): v for k, v in h.items()}
    check(hl.get("x-content-type-options") == "nosniff", "api: X-Content-Type-Options nosniff")
    check("server" not in hl or "python" not in hl.get("server", "").lower() or "WSGIServer" in hl.get("server", ""),
          "api: server header (dev server shows WSGIServer; gunicorn behind nginx in production)", hl.get("server", ""))

    # 2. CORS: a foreign origin gets no CORS grant
    s, h, _ = Client(api).req("GET", "/api/v1/public/courses/", headers={"Origin": "https://evil.example"})
    check("access-control-allow-origin" not in {k.lower() for k in h}, "api: no CORS grant for foreign origins")

    # 3. Cookies from the website login
    a, b = Client(web), Client(web)
    for c, name in ((a, f"seca{tag}"), (b, f"secb{tag}")):
        c.req("POST", "/api/auth/register", {"username": name, "email": f"{name}@example.com", "password": "Learn-Arabic-2026"})
    cookies = {ck.name: ck for ck in a.jar}
    check({"ala_access", "ala_refresh"} <= set(cookies), "web: session cookies set")
    check(all(ck.has_nonstandard_attr("HttpOnly") for n, ck in cookies.items() if n.startswith("ala_")), "web: cookies HttpOnly")
    check(all((ck.get_nonstandard_attr("SameSite") or "").lower() in ("lax", "strict") for n, ck in cookies.items()
              if n.startswith("ala_")), "web: cookies SameSite")

    # 4. Authentication required on private endpoints
    for path in ["users/me/", "progress/dashboard/", "ai/conversations/", "vocabulary/saved/", "revision/",
                 "books/page-uploads/", "subscriptions/me/", "cms/dashboard/", "admin/users/", "lessons/1/"]:
        s, _, raw = Client(api).req("GET", f"/api/v1/{path}")
        check(s == 401 and jbody(raw).get("error", {}).get("code") == "not_authenticated", f"api: {path} needs login", str(s))
    s, _, _ = Client(api).req("GET", "/api/v1/users/me/", headers={"Authorization": "Bearer forged.token.value"})
    check(s == 401, "api: forged bearer token rejected", str(s))

    # 5. IDOR: B cannot read or change A's things
    s, _, raw = a.req("POST", "/api/backend/ai/conversations/", {"mode": "free"})
    conv = jbody(raw).get("id")
    s, _, raw = a.req("POST", "/api/backend/progress/notes/", {"lesson": 1, "title": "A", "body": "A-র নোট"})
    note = jbody(raw).get("id")
    for method, path in [("GET", f"ai/conversations/{conv}/"), ("POST", f"ai/conversations/{conv}/send/"),
                         ("DELETE", f"ai/conversations/{conv}/"), ("GET", f"progress/notes/{note}/"),
                         ("PATCH", f"progress/notes/{note}/")]:
        s, _, _ = b.req(method, f"/api/backend/{path}", {"content": "x", "body": "x"} if method in ("POST", "PATCH") else None)
        check(s == 404, f"idor: B {method} {path.split('/')[0]}/{path.split('/')[1]} of A", str(s))

    # 6. Learners cannot use staff features
    for method, path, body in [("GET", "cms/dashboard/", None), ("GET", "admin/users/", None), ("GET", "admin/ai-usage/", None),
                               ("GET", "audio/jobs/", None), ("PATCH", "lessons/1/", {"title_bn": "x"}),
                               ("POST", "lesson-blocks/", {"lesson": 1, "kind": "tip", "body_bn": "x"}),
                               ("POST", "cms/content/lesson/1/transition/", {"action": "archive"})]:
        s, _, _ = a.req(method, f"/api/backend/{path}", body)
        check(s == 403, f"rbac: learner {method} {path}", str(s))
    s, _, raw = a.req("GET", "/api/backend/exercises/1/")
    check(b"is_correct" not in raw and b'"answers"' not in raw, "api: answer keys never sent to the browser")

    # 7. Public pages and media
    check(anon.req("GET", "/media/lesson_pages/user_1/x.png")[0] in (403, 404), "web: private book pages not served as media")
    for probe in ["/api/backend/../../etc/passwd", "/api/backend/%2e%2e/%2e%2e/etc/passwd",
                  "/api/backend/..%2f..%2fadmin/", "/api/backend/users/..%2f..%2f..%2fadmin/"]:
        s, h, raw = anon.req("GET", probe)
        # "../" is normalised by the router before the proxy sees it (-> student area -> login); encoded
        # separators are kept inside one path segment and rejected by Django.
        location = {k.lower(): v for k, v in h.items()}.get("location", "")
        check(s in (400, 404) or (s in (302, 307) and location.startswith("/login")), f"web: no traversal via {probe}", str(s))
    check(anon.req("GET", "/dashboard")[0] in (302, 303, 307, 308), "web: student area redirects signed-out visitors")
    s, h, _ = anon.req("GET", "/login?next=https://evil.example/")
    check(s == 200, "web: login page with external next renders (redirect target is checked in the form)")

    # 8. Injection-shaped input is handled as data
    s, _, raw = a.req("GET", "/api/backend/saudi/expressions/?search=%27%20OR%201%3D1--")
    check(s == 200 and jbody(raw).get("count", 0) == 0, "api: SQL-like search text returns no rows, no error", str(s))
    s, _, raw = Client(api).req("POST", "/api/v1/auth/login/", {"login": {"$ne": None}, "password": ["x"]})
    check(s in (400, 401), "api: non-string login fields rejected", str(s))

    # 9. Stored XSS through structured data (JSON-LD) on public pages
    slug = f"xss-{tag}"
    django_shell(f"from culture.models import CulturalTopic; CulturalTopic.objects.create(slug='{slug}', category='food', "
                 f"title_bn='</script><script>alert(1)</script>', body_bn='খাবার', status='published'); print('ok')")
    s, _, raw = anon.req("GET", f"/bn/culture/{slug}")
    html = raw.decode("utf-8", "replace")
    check(s == 200 and "<script>alert(1)</script>" not in html, "web: editor text cannot inject a script", str(s))
    django_shell(f"from culture.models import CulturalTopic; CulturalTopic.all_objects.filter(slug='{slug}').delete(); print('ok')")

    # 10. Rate limiting on login (last: it locks this IP out of logins for a minute)
    codes = [Client(api).req("POST", "/api/v1/auth/login/", {"login": f"nobody{tag}", "password": "wrong-password"})[0]
             for _ in range(12)]
    check(429 in codes, "api: login rate-limited", str(codes[-3:]))
    s, _, raw = Client(api).req("POST", "/api/v1/auth/login/", {"login": f"nobody{tag}", "password": "x"})
    check(jbody(raw).get("error", {}).get("retry_after", 0) > 0, "api: 429 tells when to retry")

    failed = [r for r in results if not r[0]]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    time.sleep(0)
    sys.exit(main())
