# Run ChainCast on Render

The same `python bot.py` command supports two modes:

- On your PC, it polls Telegram while the terminal is running.
- On a Render Web Service, it automatically uses the service's public URL to register a Telegram webhook and listen on Render's `PORT`.

## Configure the existing Web Service

1. Push these changes to the GitHub branch linked to your existing Render service.
2. In Render **Settings**, use:

   | Setting | Value |
   | --- | --- |
   | Runtime | Python 3 |
   | Build Command | `pip install -r requirements.txt` |
   | Start Command | `python bot.py` |
   | Health Check Path | Leave blank to use Render's default TCP check |

   The committed `.python-version` selects the latest Python 3.12 patch. If you previously set `PYTHON_VERSION` in Render Environment, remove that override so this file takes effect.

3. In Render **Environment**, set:

   | Variable | Value |
   | --- | --- |
   | `TELEGRAM_TOKEN` | Your existing Telegram bot token |
   | `JUNE_API_KEY` | Your existing JUNE API key |
   | `WEBHOOK_SECRET` | A generated random secret containing only letters, digits, `_`, or `-` (up to 256 characters) |

   Generate the secret in the Render dashboard, or use `python -c "import secrets; print(secrets.token_urlsafe(32))"` locally and paste it directly into Render Environment. Keep secrets out of Git and chat messages. Render supplies `RENDER_EXTERNAL_URL` and `PORT` automatically. You do not need to set `WEBHOOK_URL` on Render.

4. Stop the local bot with **Ctrl+C** before deploying. A local polling process will remove the cloud webhook when it starts; use only one instance of this bot token.
5. Save the settings and deploy the latest commit. The bot registers the webhook itself; no manual Telegram API request is needed.
6. Wait for the deploy to show **Live**, then send `/start` and `/cryptonews` in Telegram. Replies should still work with your local terminal closed.

The public service URL is an update receiver, not a website. Opening `/` in a browser can return **404**, and a GET to `/telegram` can return **405**; this is expected. Leave the HTTP health-check path blank as above. Incoming Telegram POST requests to `/telegram` must contain the matching secret header.

## Free service behavior

Render Free web services sleep after 15 minutes without incoming traffic. A Telegram webhook request wakes the service automatically. The first response after sleep can take about a minute or longer, so this is suitable for a personal project/demo rather than guaranteed immediate responses. Continuous operation without idle sleep requires a paid instance.

Once deployed, running the local polling mode again removes the registered webhook. Stop the local copy and restart/redeploy the Render service to register the cloud webhook again.

## Verify changes without contacting Telegram

```powershell
python -m unittest discover -s tests -v
```

References: [Render Free services](https://render.com/docs/free), [default environment variables](https://render.com/docs/environment-variables), [health checks](https://render.com/docs/health-checks), [Python versions](https://render.com/docs/python-version), and [python-telegram-bot webhooks](https://docs.python-telegram-bot.org/en/v22.7/telegram.ext.application.html#telegram.ext.Application.run_webhook).
