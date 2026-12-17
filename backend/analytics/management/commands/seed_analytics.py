import random
import uuid
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from analytics.models import ActivityEvent, AppUser
from videos.models import Video


SAMPLE_USERS = [
    ("aarav_sharma", "aarav.sharma@example.com", "Aarav Sharma", "India", "Bengaluru", "mobile", "android"),
    ("priya_nair", "priya.nair@example.com", "Priya Nair", "India", "Kochi", "mobile", "ios"),
    ("rohan_verma", "rohan.verma@example.com", "Rohan Verma", "India", "Mumbai", "desktop", "web"),
    ("ananya_iyer", "ananya.iyer@example.com", "Ananya Iyer", "India", "Chennai", "mobile", "android"),
    ("maya_patel", "maya.patel@example.com", "Maya Patel", "UK", "London", "mobile", "ios"),
    ("liam_chen", "liam.chen@example.com", "Liam Chen", "Singapore", "Singapore", "tablet", "ios"),
    ("sofia_garcia", "sofia.garcia@example.com", "Sofia Garcia", "USA", "Austin", "mobile", "android"),
    ("dev_kapoor", "dev.kapoor@example.com", "Dev Kapoor", "India", "Delhi", "desktop", "web"),
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Arjun", "Reyansh", "Kabir", "Ishaan", "Rohan", "Dev", "Karan",
    "Priya", "Ananya", "Diya", "Aanya", "Kavya", "Meera", "Sneha", "Pooja", "Neha", "Riya",
    "Liam", "Noah", "Oliver", "Elijah", "Lucas", "Mason", "Ethan", "Daniel", "Leo", "Henry",
    "Maya", "Sofia", "Emma", "Olivia", "Ava", "Mia", "Elena", "Chloe", "Zara", "Nina",
]

LAST_NAMES = [
    "Sharma", "Verma", "Nair", "Iyer", "Patel", "Kapoor", "Reddy", "Rao", "Gupta", "Mehta",
    "Singh", "Kumar", "Joshi", "Menon", "Das", "Bose", "Malhotra", "Bhat", "Kulkarni", "Desai",
    "Chen", "Wang", "Kim", "Tanaka", "Garcia", "Martinez", "Brown", "Taylor", "Wilson", "Lee",
]

LOCATIONS = [
    ("India", "Bengaluru"), ("India", "Mumbai"), ("India", "Delhi"), ("India", "Hyderabad"),
    ("India", "Chennai"), ("India", "Pune"), ("India", "Kochi"), ("India", "Kolkata"),
    ("USA", "Austin"), ("USA", "San Francisco"), ("USA", "New York"), ("USA", "Seattle"),
    ("UK", "London"), ("UK", "Manchester"), ("Singapore", "Singapore"),
    ("Canada", "Toronto"), ("Australia", "Sydney"), ("Germany", "Berlin"),
    ("UAE", "Dubai"), ("Japan", "Tokyo"),
]

INTEREST_SEARCH_POOLS = {
    "food": ["street food india", "cooking hacks", "quick recipes", "bengaluru cafe", "biryani recipe", "dessert ideas"],
    "travel": ["travel vlogs", "ocean waves", "sunset beach", "solo travel", "coastal vibes", "mountain trek"],
    "tech": ["coding tips", "python tricks", "tech setup", "ai tools", "desk tour", "tech reviews"],
    "fitness": ["fitness workout", "gym motivation", "hiit cardio", "yoga flow", "protein meals", "morning run"],
    "music": ["classical dance", "music covers", "indie songs", "dance challenge", "trending audio", "guitar riff"],
    "pets": ["dog videos", "cute pets", "funny cats", "puppy training", "nature walk", "wildlife clips"],
    "comedy": ["comedy skits", "standup clips", "office humor", "viral memes", "prank videos", "daily fails"],
    "lifestyle": ["latte art", "minimalist decor", "coffee recipe", "aesthetic vlog", "morning routine", "study with me"],
}

SEARCH_POOLS = {
    "aarav_sharma": INTEREST_SEARCH_POOLS["food"],
    "priya_nair": INTEREST_SEARCH_POOLS["travel"],
    "rohan_verma": INTEREST_SEARCH_POOLS["tech"],
    "ananya_iyer": INTEREST_SEARCH_POOLS["music"],
    "maya_patel": INTEREST_SEARCH_POOLS["lifestyle"],
    "liam_chen": ["gaming clips", "neon city", "drone shots", "tech reviews", "fast cars"],
    "sofia_garcia": INTEREST_SEARCH_POOLS["pets"],
    "dev_kapoor": INTEREST_SEARCH_POOLS["comedy"],
}

FILTER_TAGS = ["trending", "music", "food", "travel", "comedy", "tech", "fitness", "pets", "nature", "lifestyle"]
SHARE_CHANNELS = ["whatsapp", "instagram", "copy_link", "x", "telegram"]
PROFILE_FIELDS = ["bio", "avatar", "preferred_language", "notification_settings", "display_name"]
SIGNUP_SOURCES = ["organic", "referral", "social", "paid_ad"]
INTEREST_KEYS = list(INTEREST_SEARCH_POOLS.keys())


class Command(BaseCommand):
    help = "Seed AppUser records and realistic ActivityEvent history (supports --users N and --reset)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--users",
            type=int,
            default=8,
            help="Total number of users to seed (default: 8). Use --users 10000 for large dataset.",
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing AppUser and ActivityEvent rows before seeding.",
        )
        parser.add_argument(
            "--min-sessions",
            type=int,
            default=1,
            help="Minimum sessions per generated user (default: 1 for large runs, 4 for small runs).",
        )
        parser.add_argument(
            "--max-sessions",
            type=int,
            default=3,
            help="Maximum sessions per generated user (default: 3 for large runs, 7 for small runs).",
        )

    def handle(self, *args, **options):
        target_users = max(1, int(options["users"]))
        reset = options["reset"]
        is_large = target_users > 100

        min_sessions = options["min_sessions"] if is_large else 4
        max_sessions = max(min_sessions, options["max_sessions"] if is_large else 7)

        if reset:
            self.stdout.write("Clearing existing ActivityEvent and AppUser rows...")
            deleted_events, _ = ActivityEvent.objects.all().delete()
            deleted_users, _ = AppUser.objects.all().delete()
            self.stdout.write(f"Cleared {deleted_users} users and {deleted_events} events.")

        if AppUser.objects.exists() and not reset:
            self.stdout.write(
                self.style.WARNING(
                    "AppUser data already exists. Skipping seed (pass --reset to reseed)."
                )
            )
            return

        rng = random.Random(42)
        now = timezone.now()
        videos = list(Video.objects.all())
        num_videos = len(videos)

        users_to_create: list[AppUser] = []
        user_search_pools: list[list[str]] = []
        user_signup_times: list = []

        # Create the named sample users first (up to target_users)
        for username, email, full_name, country, city, device_type, platform in SAMPLE_USERS[:target_users]:
            signup_at = now - timedelta(days=rng.randint(22, 30), hours=rng.randint(0, 12))
            users_to_create.append(
                AppUser(
                    id=uuid.uuid4(),
                    username=username,
                    email=email,
                    full_name=full_name,
                    country=country,
                    city=city,
                    device_type=device_type,
                    platform=platform,
                    is_active=True,
                    created_at=signup_at,
                    last_active_at=signup_at,
                )
            )
            user_search_pools.append(SEARCH_POOLS[username])
            user_signup_times.append(signup_at)

        # Generate remaining random users if target_users > len(SAMPLE_USERS)
        for idx in range(len(users_to_create), target_users):
            first = rng.choice(FIRST_NAMES)
            last = rng.choice(LAST_NAMES)
            country, city = rng.choice(LOCATIONS)
            device_type = rng.choices(["mobile", "desktop", "tablet"], weights=[72, 18, 10], k=1)[0]
            if device_type == "desktop":
                platform = "web"
            else:
                platform = rng.choices(["android", "ios"], weights=[58, 42], k=1)[0]
            signup_at = now - timedelta(
                days=rng.randint(1, 30),
                hours=rng.randint(0, 23),
                minutes=rng.randint(0, 59),
            )
            username = f"{first.lower()}_{last.lower()}_{idx}"
            email = f"{first.lower()}.{last.lower()}.{idx}@example.com"
            interest = rng.choice(INTEREST_KEYS)
            pool = INTEREST_SEARCH_POOLS[interest]

            users_to_create.append(
                AppUser(
                    id=uuid.uuid4(),
                    username=username,
                    email=email,
                    full_name=f"{first} {last}",
                    country=country,
                    city=city,
                    device_type=device_type,
                    platform=platform,
                    is_active=rng.random() < 0.94,
                    created_at=signup_at,
                    last_active_at=signup_at,
                )
            )
            user_search_pools.append(pool)
            user_signup_times.append(signup_at)

        self.stdout.write(f"Inserting {len(users_to_create)} users...")
        with transaction.atomic():
            AppUser.objects.bulk_create(users_to_create, batch_size=2000)

        total_events = 0
        event_batch: list[ActivityEvent] = []
        flush_threshold = 5000
        users_to_update: list[AppUser] = []

        weights_search = [5, 4, 3, 2, 1, 1]
        scroll_min, scroll_max = (1, 3) if is_large else (2, 5)
        search_min, search_max = (1, 2) if is_large else (1, 3)

        def flush_events():
            nonlocal total_events
            if event_batch:
                ActivityEvent.objects.bulk_create(event_batch, batch_size=2500)
                total_events += len(event_batch)
                event_batch.clear()

        for u_idx, user in enumerate(users_to_create):
            signup_at = user_signup_times[u_idx]
            search_pool = user_search_pools[u_idx]
            latest_ts = signup_at
            u_id = user.id
            platform = user.platform
            device_type = user.device_type

            # Signup event
            event_batch.append(
                ActivityEvent(
                    user_id=u_id,
                    event_type=ActivityEvent.EVENT_SIGNUP,
                    session_id=f"s-{u_idx}-init",
                    metadata={"source": rng.choice(SIGNUP_SOURCES)},
                    created_at=signup_at,
                )
            )

            num_sessions = rng.randint(min_sessions, max_sessions)
            max_days_back = max(0, (now - signup_at).days)

            for s_idx in range(num_sessions):
                session_id = f"s-{u_idx}-{s_idx}"
                session_start = now - timedelta(
                    days=rng.randint(0, max_days_back),
                    hours=rng.randint(0, 23),
                    minutes=rng.randint(0, 59),
                )
                if session_start < signup_at:
                    session_start = signup_at + timedelta(minutes=rng.randint(1, 45))
                if session_start > now:
                    session_start = now - timedelta(minutes=rng.randint(1, 10))

                cursor_ts = session_start

                # Login
                event_batch.append(
                    ActivityEvent(
                        user_id=u_id,
                        event_type=ActivityEvent.EVENT_LOGIN,
                        session_id=session_id,
                        metadata={"platform": platform, "device_type": device_type},
                        created_at=cursor_ts,
                    )
                )
                cursor_ts += timedelta(seconds=rng.randint(4, 20))

                # Page load
                event_batch.append(
                    ActivityEvent(
                        user_id=u_id,
                        event_type=ActivityEvent.EVENT_PAGE_LOAD,
                        session_id=session_id,
                        metadata={"page": 1, "feed": "home"},
                        created_at=cursor_ts,
                    )
                )
                cursor_ts += timedelta(seconds=rng.randint(3, 15))

                # Optional shuffle / filter
                if rng.random() < 0.55:
                    event_batch.append(
                        ActivityEvent(
                            user_id=u_id,
                            event_type=ActivityEvent.EVENT_SHUFFLE,
                            session_id=session_id,
                            metadata={"seed": f"seed-{rng.randint(1000, 9999)}"},
                            created_at=cursor_ts,
                        )
                    )
                    cursor_ts += timedelta(seconds=rng.randint(3, 12))

                if rng.random() < 0.5:
                    event_batch.append(
                        ActivityEvent(
                            user_id=u_id,
                            event_type=ActivityEvent.EVENT_FILTER,
                            session_id=session_id,
                            metadata={"filter_tag": rng.choice(FILTER_TAGS)},
                            created_at=cursor_ts,
                        )
                    )
                    cursor_ts += timedelta(seconds=rng.randint(4, 15))

                # Search queries
                w = weights_search[: len(search_pool)]
                for _ in range(rng.randint(search_min, search_max)):
                    q = rng.choices(search_pool, weights=w, k=1)[0]
                    event_batch.append(
                        ActivityEvent(
                            user_id=u_id,
                            event_type=ActivityEvent.EVENT_SEARCH,
                            search_query=q,
                            session_id=session_id,
                            metadata={"results_count": rng.randint(0, 24)},
                            created_at=cursor_ts,
                        )
                    )
                    cursor_ts += timedelta(seconds=rng.randint(6, 35))

                # Video engagement & scrolls
                for scroll_idx in range(rng.randint(scroll_min, scroll_max)):
                    video = videos[rng.randrange(num_videos)] if num_videos else None
                    v_id = video.id if video else None
                    event_batch.append(
                        ActivityEvent(
                            user_id=u_id,
                            event_type=ActivityEvent.EVENT_SCROLL,
                            video_id=v_id,
                            session_id=session_id,
                            metadata={"scroll_depth": scroll_idx + 1, "direction": "down"},
                            created_at=cursor_ts,
                        )
                    )
                    cursor_ts += timedelta(seconds=rng.randint(2, 5))

                    if video:
                        event_batch.append(
                            ActivityEvent(
                                user_id=u_id,
                                event_type=ActivityEvent.EVENT_VIEW,
                                video_id=v_id,
                                session_id=session_id,
                                metadata={"position": scroll_idx + 1},
                                created_at=cursor_ts,
                            )
                        )
                        max_dur = max(video.duration_seconds, 10)
                        if rng.random() < 0.25:
                            watch_s = rng.randint(1, min(4, max_dur))
                            event_batch.append(
                                ActivityEvent(
                                    user_id=u_id,
                                    event_type=ActivityEvent.EVENT_SKIP,
                                    video_id=v_id,
                                    watch_duration_seconds=watch_s,
                                    session_id=session_id,
                                    metadata={"reason": "fast_swipe"},
                                    created_at=cursor_ts + timedelta(seconds=watch_s),
                                )
                            )
                        else:
                            watch_s = rng.randint(max(3, max_dur // 3), max_dur)
                            event_batch.append(
                                ActivityEvent(
                                    user_id=u_id,
                                    event_type=ActivityEvent.EVENT_WATCH_TIME,
                                    video_id=v_id,
                                    watch_duration_seconds=watch_s,
                                    session_id=session_id,
                                    metadata={"video_duration": max_dur},
                                    created_at=cursor_ts + timedelta(seconds=watch_s),
                                )
                            )
                            if rng.random() < 0.40:
                                event_batch.append(
                                    ActivityEvent(
                                        user_id=u_id,
                                        event_type=ActivityEvent.EVENT_LIKE,
                                        video_id=v_id,
                                        session_id=session_id,
                                        created_at=cursor_ts + timedelta(seconds=watch_s + 1),
                                    )
                                )
                                if rng.random() < 0.12:
                                    event_batch.append(
                                        ActivityEvent(
                                            user_id=u_id,
                                            event_type=ActivityEvent.EVENT_UNLIKE,
                                            video_id=v_id,
                                            session_id=session_id,
                                            created_at=cursor_ts + timedelta(seconds=watch_s + 3),
                                        )
                                    )
                            if rng.random() < 0.18:
                                event_batch.append(
                                    ActivityEvent(
                                        user_id=u_id,
                                        event_type=ActivityEvent.EVENT_SHARE,
                                        video_id=v_id,
                                        session_id=session_id,
                                        metadata={"share_channel": rng.choice(SHARE_CHANNELS)},
                                        created_at=cursor_ts + timedelta(seconds=watch_s + 2),
                                    )
                                )
                        cursor_ts += timedelta(seconds=watch_s + rng.randint(2, 8))

                # Occasional profile update
                if rng.random() < 0.18:
                    event_batch.append(
                        ActivityEvent(
                            user_id=u_id,
                            event_type=ActivityEvent.EVENT_PROFILE_UPDATE,
                            session_id=session_id,
                            metadata={"updated_fields": [rng.choice(PROFILE_FIELDS)]},
                            created_at=cursor_ts,
                        )
                    )
                    cursor_ts += timedelta(seconds=rng.randint(3, 10))

                # Logout
                event_batch.append(
                    ActivityEvent(
                        user_id=u_id,
                        event_type=ActivityEvent.EVENT_LOGOUT,
                        session_id=session_id,
                        created_at=cursor_ts,
                    )
                )

                if cursor_ts > latest_ts:
                    latest_ts = cursor_ts

            user.last_active_at = min(latest_ts, now)
            users_to_update.append(user)

            if len(event_batch) >= flush_threshold:
                flush_events()

        flush_events()

        with transaction.atomic():
            AppUser.objects.bulk_update(users_to_update, ["last_active_at"], batch_size=2000)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(users_to_create)} users and {total_events} activity events."
            )
        )
