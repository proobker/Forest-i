# 🧠 Local AI and automatic Telegram alerts

forest-i uses a local AI model for two jobs:

| Job | When | If the AI is off or down |
|---|---|---|
| 🔥 **Fire or not?** Looks at the sensor readings and the camera photo | Every 2 min, and at once when a rule fires (gas spike, heat, flame colour) | The rules decide, as before: every rule hit is an alert |
| 📝 **Writes the report** A short summary for WhatsApp and Telegram | On **Write report**, and every hour automatically to Telegram | A plain summary from the rules is sent instead |

The AI runs on your own computer with [Ollama](https://ollama.com). No cloud, no key, and the data stays on your network.

## 1. Install Ollama and a model

On a laptop or PC (Windows, Mac or Linux), install Ollama from [ollama.com/download](https://ollama.com/download), then:

```bash
ollama pull gemma3:4b      # about 3 GB, understands text and photos
```

Smaller computers: `gemma3:1b` (text only, set `FI_AI_VISION=0`). A **Raspberry Pi 3 is too small** to run a model. Run Ollama on a laptop on the same Wi-Fi and point the Pi at it (step 2).

## 2. Point forest-i at it

| Where forest-i runs | Ollama runs on | Put this in `forest-i.env` |
|---|---|---|
| Same laptop | Same laptop | nothing, it's the default |
| Docker on the laptop | The laptop | nothing, the image already uses `host.docker.internal` |
| Raspberry Pi | A laptop at `192.168.1.50` | `FI_AI_URL=http://192.168.1.50:11434/v1/chat/completions` |

For the last two, Ollama must listen on the network: set `OLLAMA_HOST=0.0.0.0` on the laptop and restart Ollama.

Check it: the **System health** card shows **AI fire check** with the latest answer, e.g. `✅ no fire (85%) · 17:20 · Gas is at baseline`.

## 3. Automatic Telegram messages every hour

The dashboard's **Send on WhatsApp** button still works by hand. Messages that go out **on their own** use a free Telegram bot (free WhatsApp sending isn't available):

1. In Telegram, open **@BotFather**, send `/newbot` and pick a name. It gives you a **token** like `123456:ABC-xyz`.
2. Open your new bot and press **Start** (or add it to the team's group and send any message there).
3. Open `https://api.telegram.org/bot<token>/getUpdates` in a browser. Find `"chat":{"id": ...}`. That number is the **chat id** (groups start with `-`).
4. Add both to `forest-i.env` and restart forest-i:

```bash
FI_TELEGRAM_TOKEN=123456:ABC-xyz
FI_TELEGRAM_CHAT_ID=987654321
```

What gets sent:

- 📝 **Every hour:** the situation report (change with `FI_REPORT_EVERY_MIN`, `0` stops it).
- 🚨 **At once:** every new **high** or **critical** alert, such as a smoke spike the AI confirmed, an AI fire alert or an SW2 field report.

For the whole team, put the bot in a Telegram group and use the group's chat id. Keep the token secret: anyone with it can post as the bot.

## How the fire check decides

```mermaid
flowchart LR
    R["📟 Rule fires<br/>gas spike · heat · flame colour"] --> Q{"🧠 AI on?"}
    T["⏱️ Every 2 min"] --> AI
    Q -->|no| A["🚨 Alert"]
    Q -->|yes| AI["🧠 AI looks at readings + photo"]
    AI -->|fire| A
    AI -->|not fire| L["📜 Logged, no alert"]
    AI -->|down or no answer| A
```

- The AI gets: the latest reading of every device (temperature, humidity, gas, baseline, % rise, warm-up, wiring), how much of the frame is flame-coloured, the rule hits, and the camera photo.
- It answers `{"fire": true/false, "confidence": 0-100, "reason": "..."}`.
- **Fire:** the alert is raised with the AI's reason added, e.g. `... AI 88% sure: Gas jumped fast and flames are visible`.
- **Not fire:** no alert. The Activity card logs what the AI dismissed and why.
- **AI finds fire with no rule hit:** an `ai_fire` alert, critical from 80 % confidence.
- **Not checked by the AI:** low humidity, offline devices, wiring faults and SW2 field reports. These always alert.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `FI_AI_URL` | `http://localhost:11434/v1/chat/completions` | Any OpenAI-style chat API. Empty turns the AI off |
| `FI_AI_MODEL` | `gemma3:4b` | Ollama model name |
| `FI_AI_VISION` | `1` | Send the camera photo. `0` for text-only models |
| `FI_AI_CHECK_S` | `120` | Seconds between fire checks |
| `FI_AI_KEY` / `FI_AI_EFFORT` | empty | Only for cloud APIs such as Gemini |
| `FI_WHATSAPP_TO` | empty | Number for the dashboard's WhatsApp button, with country code |
| `FI_TELEGRAM_TOKEN` | empty | Bot token from @BotFather |
| `FI_TELEGRAM_CHAT_ID` | empty | Your chat or the team group |
| `FI_REPORT_EVERY_MIN` | `60` | Minutes between automatic reports |

Cloud instead of local still works, e.g. Gemini: `FI_AI_URL=https://generativelanguage.googleapis.com/v1beta/openai/chat/completions`, `FI_AI_MODEL=gemini-flash-latest`, `FI_AI_KEY=<free key>`.

## Troubleshooting

| You see | Fix |
|---|---|
| **AI fire check: rules (AI unavailable: ...)** | Is Ollama running? `ollama list`. From the Pi: `curl http://<laptop>:11434/api/tags`. Check `OLLAMA_HOST=0.0.0.0` |
| Fire check is slow | Normal on a CPU: 10–60 s with a photo. Use `gemma3:1b` with `FI_AI_VISION=0`, or a bigger `FI_AI_CHECK_S` |
| Model error about images | The model can't read photos. Set `FI_AI_VISION=0` |
| **Auto Telegram report: off** | Set both `FI_TELEGRAM_TOKEN` and `FI_TELEGRAM_CHAT_ID`, then restart |
| Activity says **Telegram NOT sent** | `401`: wrong token. `400 chat not found`: wrong chat id, or you never pressed **Start**. Redo step 3 |

## Limits

- The AI can be wrong both ways. It has no labelled fire data and we don't claim an accuracy number. Every alert still means "go and check".
- A small model on a CPU is slow, so the AI adds 10–60 s before a smoke alert. Without the AI the rules alert in 2 s.
- The AI does not make the risk score. The 0–100 score is still the explained checklist, so every number can be checked.
