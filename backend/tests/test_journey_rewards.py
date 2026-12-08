import asyncio

from sqlalchemy import select
from sqlalchemy.orm import Session
from test_access_api import authorization, client_for, database, path, sign_in  # noqa: F401

from app.api.learning import release
from app.database.learning import LessonProgress
from app.database.models import Account, ClassroomMembership, School
from app.services.journey_rewards import WORLDS, achievements


def test_world_and_journey_require_every_current_station():
    vision = WORLDS["visual_intelligence"].stations
    all_stations = {station for world in WORLDS.values() for station in world.stations}
    incomplete = achievements(release()["worlds"], all_stations - {vision[-1]})
    assert incomplete["completed"] == incomplete["total"] - 1
    assert [item["id"] for item in incomplete["collectibles"] if not item["earned"]] == [
        "goggles", "wristband",
    ]
    complete = achievements(release()["worlds"], all_stations)
    assert complete["cubes"] == 10 * complete["completed"]
    assert complete["untilNextLevel"] == 0
    assert complete["levelProgress"] == 1
    assert len({item["id"] for item in complete["collectibles"] if item["earned"]}) == 6


def test_saved_completion_awards_once_without_scores_and_stays_classroom_scoped(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    async def scenario():
        async with client_for(settings) as client:
            learner = authorization((await sign_in(client, alpha, "student"))["session_token"])
            other = authorization((await sign_in(client, beta, "student"))["session_token"])
            registration = await client.post(path(alpha, "auth/student/register"), json={
                "username": "reward-classmate",
                "password": "A synthetic classmate passphrase",
                "classroom_code": alpha.classroom_code,
            })
            assert registration.status_code == 201
            classmate = authorization(registration.json()["session_token"])

            with Session(engine) as db, db.begin():
                member = db.scalars(
                    select(ClassroomMembership)
                    .join(Account, Account.id == ClassroomMembership.account_id)
                    .join(School, School.id == ClassroomMembership.school_id)
                    .where(School.slug == alpha.slug, Account.username_key == "student")
                ).one()
                stations = WORLDS["discover_ai"].stations
                for key in stations:
                    db.add(LessonProgress(
                        school_id=member.school_id, classroom_id=member.classroom_id,
                        membership_id=member.id, lesson=key, release="1.0.0",
                        scene="practice", revision=1, completed=key != stations[-1],
                    ))

            async def summary(school, who):
                response = await client.get(path(school, "learning/worlds"), headers=who)
                assert response.status_code == 200
                return response.json()["achievements"]

            partial = await summary(alpha, learner)
            assert partial["completed"] == 3 and partial["level"] == 2
            assert not any(item["earned"] for item in partial["collectibles"])
            with Session(engine) as db, db.begin():
                db.scalars(select(LessonProgress).where(
                    LessonProgress.lesson == stations[-1],
                    LessonProgress.completed.is_(False),
                )).one().completed = True
            finished = await summary(alpha, learner)
            assert finished["cubes"] == 40
            assert [item["id"] for item in finished["collectibles"] if item["earned"]] == ["tool-caddy"]
            resumed = authorization((await sign_in(client, alpha, "student"))["session_token"])
            assert await summary(alpha, resumed) == finished
            assert await summary(alpha, classmate) == await summary(beta, other)
            assert (await summary(beta, other))["completed"] == 0

    asyncio.run(scenario())
