# Setup Guide (macOS) — Hinglish

## 1. Project run karna (terminal)
```bash
cd ~/Desktop            # jahan folder rakhna ho
unzip learnpath-ai.zip && cd learnpath-ai      # ya: git clone <tumhari-repo-url> && cd learnpath-ai
python3 -m venv .venv                          # virtual environment banao
source .venv/bin/activate                      # activate karo (prompt me (.venv) dikhega)
pip install -r requirements.txt                # dependencies install
cp .env.example .env                           # .env banao, phir usme keys bharo
python -m pytest -v                            # tests chalao (keys ke bina bhi chalte hain)
python -m streamlit run app.py                 # app start -> http://localhost:8501
```
> Python 3.10+ chahiye. Check: `python3 --version`. Nahi hai to `brew install python`.

## 2. Gemini API key kaise milegi
1. https://aistudio.google.com kholo, Google account se login.
2. **Get API key** -> **Create API key**.
3. Key copy karke `.env` me `GEMINI_API_KEY=` ke aage paste karo (ya app ke sidebar me password box me).
4. `GEMINI_MODEL` khaali chhodo to app default `gemini-3.5-flash` use karega. Agar "model not found" aaye to AI Studio ki model list se current model ka naam daalo (workshop repo ka `gemini-2.5-flash` Google ne deprecate kar diya hai).

## 3. MCP URLs / Composio key kaise milenge
Workshop cheat sheet jo bataye wahi follow karo (reference repo Pipedream URLs use karta hai; tumhari requirement Composio bolti hai). Dono me app ko bas ek **Streamable-HTTP MCP URL** chahiye.

**Composio (jaisa Composio docs me hai):**
1. https://composio.dev par sign up -> dashboard.
2. YouTube, Google Drive aur Notion ko connect/authorize karo (OAuth login ek baar).
3. Har toolkit ke liye MCP URL copy karo -> `YOUTUBE_MCP_URL`, `GOOGLE_DRIVE_MCP_URL`, `NOTION_MCP_URL`.
4. Agar dashboard API key batata hai to `COMPOSIO_API_KEY` me daalo. App key ko `x-api-key` aur `x-consumer-api-key` dono headers me bhejta hai (Composio ke alag products alag header use karte hain).

**Pipedream (reference repo jaisa):** Pipedream MCP se YouTube/Drive/Notion ke URLs banao aur wahi URLs `.env` me daalo; `COMPOSIO_API_KEY` khaali chhod sakte ho.

> ⚠️ Ye URLs password jaise hain. Kisi ko mat bhejo, screenshot me mat dikhao, GitHub par push mat karo (`.env` already `.gitignore` me hai).

## 4. Pehli baar live test
1. App kholo -> **MCP Activity Monitor** -> teeno ke **Test connection** dabao. Green "connected" + tools ki list dikhni chahiye.
2. **Generate Learning Path** -> goal likho -> button dabao.
3. Agar "auth failed" aaye: Composio/Pipedream me app dobara authorize karo, URL dobara copy karo.
4. Agar "no suitable read-only search tool": Monitor me discovered tools dekho aur mujhe naam batao — keyword list `services/*_service.py` me badh sakti hai.

## 5. Troubleshooting
| Error | Matlab / Fix |
|---|---|
| `command not found: python3` | `brew install python` |
| `ModuleNotFoundError` | venv activate karo: `source .venv/bin/activate`, phir `pip install -r requirements.txt` |
| `Address already in use` | `python -m streamlit run app.py --server.port 8502` |
| Gemini key rejected | Key dobara copy karo (space nahi), AI Studio me enabled hai ya nahi dekho |
| Quota / 429 | 1 minute ruko ya dusri key try karo |
| Timeout | Internet check; `.env` me `MCP_TIMEOUT_SECONDS=60` |
| Empty results | Drive/Notion me us topic ka content hi nahi hai — ye normal hai, app kuch invent nahi karta |

## 6. GitHub par upload
```bash
git init && git add . && git status        # check: .env list me NAHI hona chahiye
git commit -m "LearnPath AI - NxtWave MCP workshop"
git branch -M main
git remote add origin https://github.com/<username>/learnpath-ai.git   # github.com par empty repo pehle banao
git push -u origin main
```
Push se pehle `git status` me `.env` na dikhe — agar galti se key push ho gayi to key turant revoke/regenerate karo.

## 7. (Optional) Streamlit Community Cloud
1. Repo GitHub par push karo -> https://share.streamlit.io -> **New app** -> repo + `app.py`.
2. **Advanced settings -> Secrets** me `.env` jaise keys daalo (`GEMINI_API_KEY = "..."` etc.) — app environment variables bhi padhta hai, isliye Secrets ko env me map karna padega; sabse aasan: sidebar me keys paste karo.
3. Deployed URL tumhe Streamlit dega — wo URL tab hi use karo jab app sach me deploy ho jaye.
