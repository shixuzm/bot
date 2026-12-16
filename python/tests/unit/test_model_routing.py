import sys
import unittest
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bot.domain.models import ModelMeta, ProviderProfile, ProviderProtocol
from providers.errors import (
    InvalidConfigurationError,
    ModelNotFoundError,
    ProviderNotFoundError,
    RouteNotFoundError,
    UnsupportedProtocolError,
)
from providers.routing import ModelRoute, ModelRouter, ResolvedModel


class FakeRouteReader:
    def __init__(self, route: ModelRoute | None) -> None:
        self.route = route
        self.calls: list[str] = []

    def get_route(self, route_id: str) -> ModelRoute | None:
        self.calls.append(route_id)
        if self.route is None or self.route.id != route_id:
            return None
        return self.route


class FakeProfileReader:
    def __init__(self, profile: ProviderProfile | None) -> None:
        self.profile = profile
        self.calls: list[str] = []

    def get_profile(self, profile_id: str) -> ProviderProfile | None:
        self.calls.append(profile_id)
        if self.profile is None or self.profile.id != profile_id:
            return None
        return self.profile


def make_profile(
    *,
    protocol: ProviderProtocol = ProviderProtocol.OPENAI_CHAT,
    enabled: bool = True,
    default_model_id: str | None = "model-a",
) -> ProviderProfile:
    models = [ModelMeta(model_id="model-a"), ModelMeta(model_id="model-b")]
    return ProviderProfile(
        id="profile-1",
        name="Primary Profile",
        protocol=protocol,
        base_url="https://provider.example/v1",
        models=models,
        default_model_id=default_model_id,
        enabled=enabled,
    )


class ModelRouterTests(unittest.TestCase):
    def test_resolves_explicit_route_once_into_secret_free_snapshot(self) -> None:
        profile = make_profile()
        reader = FakeProfileReader(profile)
        router = ModelRouter(reader)
        route = ModelRoute(
            id="route-1",
            profile_id=profile.id,
            model_id=" model-b ",
        )

        resolved = router.resolve(route)

        self.assertEqual(reader.calls, [profile.id])
        self.assertEqual(
            resolved,
            ResolvedModel(
                route_id="route-1",
                profile_id="profile-1",
                profile_name="Primary Profile",
                protocol=ProviderProtocol.OPENAI_CHAT,
                base_url="https://provider.example/v1",
                model_id="model-b",
                profile_version=profile.updated_at.isoformat(),
                route_version=route.updated_at.isoformat(),
            ),
        )
        self.assertNotIn("api_key", repr(resolved))
        self.assertNotIn("Authorization", repr(resolved))
        with self.assertRaises(FrozenInstanceError):
            resolved.base_url = "https://other.example/v1"

    def test_resolves_persisted_route_id_once(self) -> None:
        profile = make_profile()
        route = ModelRoute(id="stored-route", profile_id=profile.id, model_id="model-b")
        profile_reader = FakeProfileReader(profile)
        route_reader = FakeRouteReader(route)
        router = ModelRouter(profile_reader, route_reader=route_reader)

        resolved = router.resolve("stored-route")

        self.assertEqual(route_reader.calls, ["stored-route"])
        self.assertEqual(profile_reader.calls, [profile.id])
        self.assertEqual(resolved.route_id, route.id)
        self.assertEqual(resolved.route_version, route.updated_at.isoformat())
        self.assertEqual(resolved.model_id, "model-b")

    def test_missing_persisted_route_id_is_rejected(self) -> None:
        with self.assertRaises(RouteNotFoundError):
            ModelRouter(
                FakeProfileReader(make_profile()),
                route_reader=FakeRouteReader(None),
            ).resolve("missing-route")

    def test_uses_profile_default_model_when_route_does_not_override(self) -> None:
        profile = make_profile(default_model_id="model-a")
        resolved = ModelRouter(FakeProfileReader(profile)).resolve(
            ModelRoute(profile_id=profile.id)
        )

        self.assertEqual(resolved.model_id, "model-a")

    def test_profile_changes_only_affect_a_new_resolution(self) -> None:
        profile = make_profile()
        reader = FakeProfileReader(profile)
        router = ModelRouter(reader)
        route = ModelRoute(profile_id=profile.id)

        first = router.resolve(route)
        profile.base_url = "https://new-provider.example/v1"
        profile.updated_at = profile.updated_at + timedelta(seconds=1)
        second = router.resolve(route)

        self.assertEqual(first.base_url, "https://provider.example/v1")
        self.assertEqual(second.base_url, "https://new-provider.example/v1")
        self.assertNotEqual(first.profile_version, second.profile_version)
        self.assertEqual(reader.calls, [profile.id, profile.id])

    def test_missing_profile_is_rejected(self) -> None:
        with self.assertRaises(ProviderNotFoundError):
            ModelRouter(FakeProfileReader(None)).resolve(
                ModelRoute(profile_id="missing-profile")
            )

    def test_route_and_profile_must_be_enabled(self) -> None:
        profile = make_profile()
        with self.assertRaises(InvalidConfigurationError):
            ModelRouter(FakeProfileReader(profile)).resolve(
                ModelRoute(profile_id=profile.id, enabled=False)
            )

        disabled_profile = make_profile(enabled=False)
        with self.assertRaises(InvalidConfigurationError):
            ModelRouter(FakeProfileReader(disabled_profile)).resolve(
                ModelRoute(profile_id=disabled_profile.id)
            )

    def test_unsupported_protocol_is_rejected_before_factory(self) -> None:
        profile = make_profile(protocol=ProviderProtocol.ANTHROPIC_MESSAGES)
        with self.assertRaises(UnsupportedProtocolError):
            ModelRouter(FakeProfileReader(profile)).resolve(
                ModelRoute(profile_id=profile.id)
            )

    def test_unknown_explicit_model_is_rejected(self) -> None:
        profile = make_profile()
        with self.assertRaises(ModelNotFoundError):
            ModelRouter(FakeProfileReader(profile)).resolve(
                ModelRoute(profile_id=profile.id, model_id="unknown-model")
            )

    def test_missing_default_model_requires_explicit_model(self) -> None:
        profile = make_profile(default_model_id=None)
        with self.assertRaises(InvalidConfigurationError):
            ModelRouter(FakeProfileReader(profile)).resolve(
                ModelRoute(profile_id=profile.id)
            )

        resolved = ModelRouter(FakeProfileReader(profile)).resolve(
            ModelRoute(profile_id=profile.id, model_id="model-b")
        )
        self.assertEqual(resolved.model_id, "model-b")

    def test_invalid_route_identifiers_are_rejected(self) -> None:
        for kwargs in (
            {"profile_id": ""},
            {"profile_id": "profile-1", "id": ""},
            {"profile_id": "profile-1", "model_id": "   "},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    ModelRoute(**kwargs)


if __name__ == "__main__":
    unittest.main()
