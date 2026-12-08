from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from videos.models import Video


class FeedApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_videos")

    def setUp(self):
        self.client = APIClient()

    def test_feed_loads_all_videos_and_loops_back_to_top(self):
        total = Video.objects.filter(is_active=True).count()
        self.assertEqual(total, 60)

        # Fetch all 3 pages with page_size=20 (API max) and a fixed seed
        p1 = self.client.get(reverse("feed-list"), {"seed": "test-seed-1", "page": 1, "page_size": 20})
        p2 = self.client.get(reverse("feed-list"), {"seed": "test-seed-1", "page": 2, "page_size": 20})
        p3 = self.client.get(reverse("feed-list"), {"seed": "test-seed-1", "page": 3, "page_size": 20})
        # Page 4 exceeds total_pages=3 and should loop back to page 1 (cycle 2)
        p4 = self.client.get(reverse("feed-list"), {"seed": "test-seed-1", "page": 4, "page_size": 20})

        self.assertEqual(p1.status_code, status.HTTP_200_OK)
        self.assertEqual(p2.status_code, status.HTTP_200_OK)
        self.assertEqual(p3.status_code, status.HTTP_200_OK)
        self.assertEqual(p4.status_code, status.HTTP_200_OK)

        ids_p1 = [v["id"] for v in p1.data["results"]]
        ids_p2 = [v["id"] for v in p2.data["results"]]
        ids_p3 = [v["id"] for v in p3.data["results"]]
        ids_p4 = [v["id"] for v in p4.data["results"]]

        # All 60 unique videos are covered across pages 1, 2, and 3
        self.assertEqual(len(set(ids_p1 + ids_p2 + ids_p3)), 60)
        # Page 4 loops back to the exact top of the shuffled list
        self.assertTrue(p4.data["looped"])
        self.assertEqual(p4.data["cycle"], 2)
        self.assertEqual(p4.data["effective_page"], 1)
        self.assertEqual(ids_p4, ids_p1)

    def test_refresh_without_seed_shuffles_feed(self):
        orders = set()
        for _ in range(5):
            resp = self.client.get(reverse("feed-list"), {"page": 1, "page_size": 10})
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            orders.add(tuple(v["id"] for v in resp.data["results"]))

        # With 10! = 3.6M permutations, 5 refreshes should produce >1 unique ordering
        self.assertGreater(len(orders), 1)

    def test_record_view_and_like_increment(self):
        video = Video.objects.first()
        initial_views = video.views_count
        initial_likes = video.likes_count

        v_resp = self.client.post(reverse("record-view", kwargs={"pk": video.id}))
        l_resp = self.client.post(reverse("toggle-like", kwargs={"pk": video.id}), {"action": "like"})

        self.assertEqual(v_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(v_resp.data["views_count"], initial_views + 1)
        self.assertEqual(l_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(l_resp.data["likes_count"], initial_likes + 1)
