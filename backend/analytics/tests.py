from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from analytics import queries
from analytics.models import ActivityEvent, AppUser


class AnalyticsModelAndQueryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_videos")
        call_command("seed_analytics")

    def test_seed_creates_users_and_all_event_types(self):
        self.assertEqual(AppUser.objects.count(), 8)
        self.assertGreater(ActivityEvent.objects.count(), 100)
        present_types = set(
            ActivityEvent.objects.values_list("event_type", flat=True).distinct()
        )
        for expected in (
            ActivityEvent.EVENT_SEARCH,
            ActivityEvent.EVENT_VIEW,
            ActivityEvent.EVENT_LIKE,
            ActivityEvent.EVENT_WATCH_TIME,
            ActivityEvent.EVENT_SKIP,
            ActivityEvent.EVENT_SCROLL,
            ActivityEvent.EVENT_PAGE_LOAD,
            ActivityEvent.EVENT_SHUFFLE,
            ActivityEvent.EVENT_FILTER,
            ActivityEvent.EVENT_SIGNUP,
            ActivityEvent.EVENT_LOGIN,
            ActivityEvent.EVENT_LOGOUT,
        ):
            self.assertIn(expected, present_types)

    def test_top_search_queries_for_user_and_global(self):
        global_res = queries.get_top_search_queries(days=30, limit=10)
        self.assertGreater(global_res["total_search_events"], 0)
        self.assertGreater(len(global_res["top_queries"]), 0)

        user_res = queries.get_top_search_queries(
            identifier="aarav_sharma", days=30, limit=5
        )
        self.assertEqual(user_res["user"], "aarav_sharma")
        self.assertGreater(len(user_res["top_queries"]), 0)

    def test_user_profile_and_behavior_summary(self):
        profile = queries.get_user_profile("aarav_sharma")
        self.assertEqual(profile["user"]["username"], "aarav_sharma")
        self.assertGreater(profile["total_events"], 0)
        self.assertIn("top_search_queries", profile)

        summary = queries.get_behavior_summary(days=30)
        self.assertEqual(summary["scope"], "all_users")
        self.assertGreater(summary["unique_sessions"], 0)
        self.assertIn("engagement_funnel", summary)

    def test_read_only_sql_allows_select_and_blocks_writes(self):
        ok = queries.run_read_only_sql("SELECT COUNT(*) AS cnt FROM analytics_appuser")
        self.assertEqual(ok["row_count"], 1)
        self.assertEqual(ok["rows"][0]["cnt"], 8)

        blocked_delete = queries.run_read_only_sql("DELETE FROM analytics_appuser")
        self.assertIn("error", blocked_delete)

        blocked_multi = queries.run_read_only_sql(
            "SELECT * FROM analytics_appuser; DROP TABLE analytics_appuser"
        )
        self.assertIn("error", blocked_multi)

        blocked_update = queries.run_read_only_sql(
            "UPDATE analytics_appuser SET city = 'X'"
        )
        self.assertIn("error", blocked_update)

    def test_analytics_api_endpoints(self):
        client = APIClient()
        users_resp = client.get("/api/analytics/users/")
        self.assertEqual(users_resp.status_code, 200)
        self.assertEqual(len(users_resp.json()), 8)

        events_resp = client.get("/api/analytics/events/?event_type=search&limit=5")
        self.assertEqual(events_resp.status_code, 200)
        self.assertLessEqual(len(events_resp.json()), 5)
        self.assertTrue(all(e["event_type"] == "search" for e in events_resp.json()))
