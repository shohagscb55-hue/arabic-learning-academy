from core.tests.base import ApiTestCase


class AuthTests(ApiTestCase):
    def test_register_returns_tokens_and_creates_bengali_profile(self):
        r = self.client.post("/api/auth/register/", {"username": "salim", "email": "Salim@Example.com",
                                                     "password": "Very-strong-99"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertIn("access", r.data)
        profile = r.data["user"]["profile"]
        self.assertEqual(profile["native_language"], "Bengali")
        self.assertEqual(profile["arabic_level"], "absolute_beginner")
        self.assertEqual(profile["english_level"], "basic")
        self.assertEqual(len(profile["goals"]), 6)

    def test_register_rejects_weak_password_and_duplicate_email(self):
        r = self.client.post("/api/auth/register/", {"username": "xone", "email": "x1@example.com", "password": "123"},
                             format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("password", r.data)
        self.assertIn("message_bn", r.data)
        r = self.client.post("/api/auth/register/", {"username": "x2", "email": "KARIM@example.com",
                                                     "password": "Very-strong-99"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("email", r.data)

    def test_login_refresh_logout_blacklists_refresh_token(self):
        r = self.client.post("/api/auth/login/", {"username": "karim", "password": "Str0ng-pass-123"}, format="json")
        self.assertEqual(r.status_code, 200)
        refresh = r.data["refresh"]
        r2 = self.client.post("/api/auth/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(r2.status_code, 200)
        new_refresh = r2.data["refresh"]
        # rotated token is blacklisted
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": refresh}, format="json").status_code, 401)
        self.client.post("/api/auth/logout/", {"refresh": new_refresh}, format="json")
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": new_refresh}, format="json").status_code, 401)

    def test_bearer_token_grants_access(self):
        r = self.client.post("/api/auth/login/", {"username": "karim", "password": "Str0ng-pass-123"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
        self.assertEqual(self.client.get("/api/auth/me/").data["username"], "karim")

    def test_wrong_password_rejected(self):
        r = self.client.post("/api/auth/login/", {"username": "karim", "password": "nope"}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_endpoints_require_authentication(self):
        for url in ["/api/auth/me/", "/api/curriculum/courses/", "/api/progress/dashboard/",
                    "/api/ai/conversations/", "/api/videos/library/"]:
            self.assertEqual(self.client.get(url).status_code, 401, url)

    def test_profile_update_validates_goals_and_ranges(self):
        self.login()
        r = self.client.patch("/api/auth/profile/", {"goals": ["work", "speak_saudi"], "show_english": True,
                                                    "address_form": "f"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["goals"], ["work", "speak_saudi"])
        self.assertEqual(self.client.patch("/api/auth/profile/", {"goals": ["fly"]}, format="json").status_code, 400)
        self.assertEqual(self.client.patch("/api/auth/profile/", {"daily_target_minutes": 1}, format="json").status_code, 400)

    def test_login_is_rate_limited(self):
        codes = [self.client.post("/api/auth/login/", {"username": "karim", "password": "bad"}, format="json").status_code
                 for _ in range(12)]
        self.assertIn(429, codes)
