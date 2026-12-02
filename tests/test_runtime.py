import asyncio
import json
import os
import socket
import threading
import unittest
from unittest.mock import patch

import httpx
from telegram.ext import ApplicationBuilder
from telegram.request import BaseRequest

import bot


class RuntimeConfigurationTests(unittest.TestCase):
    def setUp(self):
        for patcher in (
            patch.dict(os.environ, {}, clear=True),
            patch.object(bot, "TELEGRAM_TOKEN", "123456:test_token"),
            patch.object(bot, "JUNE_API_KEY", "test_key"),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_local_run_still_uses_polling(self):
        with patch.object(bot, "build_application") as build:
            bot.main()
        build.return_value.run_polling.assert_called_once()
        build.return_value.run_webhook.assert_not_called()

    def test_render_registers_public_webhook_and_listens_on_assigned_port(self):
        os.environ.update(
            RENDER_SERVICE_TYPE="web",
            RENDER_EXTERNAL_URL="https://chaincast.example/",
            WEBHOOK_SECRET="test_secret",
            PORT="12345",
        )
        with patch.object(bot, "build_application") as build:
            bot.main()
        options = build.return_value.run_webhook.call_args.kwargs
        self.assertEqual(options["webhook_url"], "https://chaincast.example/telegram")
        self.assertEqual(options["listen"], "0.0.0.0")
        self.assertEqual(options["port"], 12345)
        self.assertEqual(options["secret_token"], "test_secret")
        build.return_value.run_polling.assert_not_called()

    def test_render_refuses_missing_secret_before_starting(self):
        os.environ["RENDER_EXTERNAL_URL"] = "https://chaincast.example"
        with patch.object(bot, "build_application") as build:
            with self.assertRaisesRegex(ValueError, "WEBHOOK_SECRET"):
                bot.main()
        build.assert_not_called()

    def test_render_refuses_invalid_url_instead_of_registering_a_broken_webhook(self):
        os.environ["WEBHOOK_SECRET"] = "test_secret"
        for url in ("http://chaincast.example", "https://chaincast.example/telegram"):
            with self.subTest(url=url), patch.object(bot, "build_application") as build:
                os.environ["WEBHOOK_URL"] = url
                with self.assertRaisesRegex(ValueError, "HTTPS base URL"):
                    bot.main()
                build.assert_not_called()

    def test_render_web_service_cannot_silently_fall_back_to_polling(self):
        os.environ["RENDER_SERVICE_TYPE"] = "web"
        with self.assertRaisesRegex(ValueError, "WEBHOOK_URL"):
            bot.main()


class FakeTelegramRequest(BaseRequest):
    """Keep every Telegram API call inside this process, including replies."""

    def __init__(self):
        self.calls = []

    @property
    def read_timeout(self):
        return 5

    async def initialize(self):
        pass

    async def shutdown(self):
        pass

    async def do_request(self, url, method, request_data=None, **kwargs):
        endpoint = url.rsplit("/", 1)[-1]
        parameters = request_data.parameters if request_data else {}
        self.calls.append((endpoint, parameters))
        if endpoint == "getMe":
            result = {"id": 123456, "is_bot": True, "first_name": "Test", "username": "ChainCastTestBot"}
        elif endpoint == "sendMessage":
            result = {
                "message_id": 1,
                "date": 1,
                "chat": {"id": parameters["chat_id"], "type": "private"},
                "text": parameters["text"],
            }
        elif endpoint in ("setWebhook", "deleteWebhook"):
            result = True
        else:
            raise AssertionError(f"Unexpected Telegram method: {endpoint}")
        return 200, json.dumps({"ok": True, "result": result}).encode()


class WebhookIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.request = FakeTelegramRequest()
        builder = ApplicationBuilder().request(self.request).get_updates_request(FakeTelegramRequest())
        with patch.object(bot, "ApplicationBuilder", return_value=builder), patch.object(
            bot, "TELEGRAM_TOKEN", "123456:test_token"
        ):
            self.app = bot.build_application()
        await self.app.initialize()
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        await self.app.updater.start_webhook(
            listen="127.0.0.1",
            port=self.port,
            url_path="telegram",
            webhook_url="https://chaincast.example/telegram",
            secret_token="test_secret",
        )
        self.client = httpx.AsyncClient(base_url=f"http://127.0.0.1:{self.port}", trust_env=False)

    async def asyncTearDown(self):
        await self.client.aclose()
        await self.app.updater.stop()
        await self.app.shutdown()

    def command_update(self, command):
        return {
            "update_id": 123,
            "message": {
                "message_id": 1,
                "date": 1,
                "chat": {"id": 42, "type": "private"},
                "from": {"id": 42, "is_bot": False, "first_name": "Tester"},
                "text": command,
                "entities": [{"type": "bot_command", "offset": 0, "length": len(command)}],
            },
        }

    async def deliver(self, command):
        response = await self.client.post(
            "/telegram",
            json=self.command_update(command),
            headers={"X-Telegram-Bot-Api-Secret-Token": "test_secret"},
        )
        self.assertEqual(response.status_code, 200)
        update = await asyncio.wait_for(self.app.update_queue.get(), timeout=2)
        await self.app.process_update(update)
        self.app.update_queue.task_done()

    async def test_authorized_webhook_dispatches_start_and_news_commands(self):
        await self.deliver("/start")
        replies = [data["text"] for endpoint, data in self.request.calls if endpoint == "sendMessage"]
        self.assertIn("Welcome to ChainCast Bot!", replies[-1])

        main_thread = threading.get_ident()

        def summarize_without_blocking_server(*args, **kwargs):
            self.assertNotEqual(threading.get_ident(), main_thread)
            return "Test news summary"

        with patch.object(bot, "get_crypto_news", return_value="Test headline"), patch.object(
            bot, "summarize", side_effect=summarize_without_blocking_server
        ):
            await self.deliver("/cryptonews")
        replies = [data["text"] for endpoint, data in self.request.calls if endpoint == "sendMessage"]
        self.assertEqual(replies[-1], "Test news summary")
        registered = [data for endpoint, data in self.request.calls if endpoint == "setWebhook"]
        self.assertEqual(registered[-1]["url"], "https://chaincast.example/telegram")
        self.assertEqual(registered[-1]["secret_token"], "test_secret")

    async def test_requests_without_the_correct_secret_are_not_processed(self):
        for headers in ({}, {"X-Telegram-Bot-Api-Secret-Token": "wrong_secret"}):
            response = await self.client.post("/telegram", json=self.command_update("/start"), headers=headers)
            self.assertEqual(response.status_code, 403)
            self.assertTrue(self.app.update_queue.empty())
        self.assertFalse(any(endpoint == "sendMessage" for endpoint, _ in self.request.calls))


if __name__ == "__main__":
    unittest.main()
