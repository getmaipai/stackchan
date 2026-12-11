---
title: "Choose your AI"
type: how-to
audience: user
---

# Choose your AI

The robot needs an AI to think and talk. Open **AI** in the dashboard. The four ways to get one are listed on the left. The one you click shows its details on the right. The one in use carries an **In use now** tag.

Not sure? Pick **MaiPai Mini AI**. It sets itself up and is the quickest way to get started. Pick the others when you want better answers or already run your own server.

| | What it is | You need |
|---|---|---|
| **MaiPai Mini AI** | The host downloads a small model and runs it on this computer. We manage it for you. | About 2 GB of disk and 2 GB of free memory, and a network connection for the one-time download |
| **MaiPai Home AI** | A Home hub on your network does the thinking. | The address of the hub |
| **Your own model** | A model server you run, like Ollama or LM Studio, plus a speech-to-text server and a text-to-speech server. | Three addresses, and the model name if your server asks for one |
| **Stock** | StackChan's own software as shipped, on the maker's hosted service. Your conversations go to their servers, outside your home. The page asks you to confirm that notice before the first switch. | <span class="planned-tag">Planned</span> It stays locked until a test build shows it works |

You do not need a terminal. The Add a robot wizard asks the same question after pairing, with a **Choose later** button if you are not ready. The older address `/brain` now opens the AI page.

## MaiPai Mini AI

Choose a bundle in the Add robot flow or on the AI page and press **Download**. The host suggests one for this computer. A suggestion is preselected on first install; a size you already chose stays selected. Each bundle includes a language model, hearing (speech recognition), and the Piper LJSpeech medium voice.

| Size | Model | Hearing | Voice | Download | Memory while running |
|---|---|---|---|---:|---:|
| Tiny | Qwen2.5 0.5B Instruct | Moonshine tiny | Piper LJSpeech medium | 0.64 GB | 1.4 GB |
| Small | Qwen3 1.7B Instruct | Moonshine base | Piper LJSpeech medium | 1.57 GB | 3.3 GB |
| Medium | Qwen3 4B Instruct 2507 | Moonshine base | Piper LJSpeech medium | 2.79 GB | 6.1 GB |
| Large | Qwen3 8B Instruct | Moonshine base | Piper LJSpeech medium | 5.32 GB | 10.1 GB |

Memory numbers use the highest measured CPU/GPU language-model RSS plus budget room for local speech models and runtime. Sizes are decimal GB. Advanced settings link to the separate voice picker. Hearing selection is not yet available. The download card names the sites before you press the button and shows a progress bar you can **Cancel**. Changing size uses the same replace flow: the old bundle is removed first, then the new one downloads after you confirm. If you pick another AI route later, the host removes MaiPai Mini AI and frees its disk space. See [Install MaiPai Mini AI](local-stack.md).

The suggested size depends on available memory and whether a GPU backend is present. On CPU-only computers it recommends one tier below the memory-based choice because model replies can be slow. See the measured tier comparison for the device classes and measurements.

## MaiPai Home AI

Type Home's address. Press **Test connection** to see that it answers, then press **Save**. Restart the host, then pair the robot with Home. See [Use MaiPai Home as the AI](with-maipai-home.md).

## Your own model

Type the model server address and the model name, then the speech-to-text and text-to-speech addresses. Each address has a **Test connection** button. See [Use your own stack](use-your-own-stack.md).

If your server needs a key, type only the name of the variable that holds it, like `MY_MODEL_KEY`. Never paste the key. The page never keeps or sends a key, and it empties the box if the text looks like a key.

## Stock

<span class="planned-tag">Planned</span> Their servers answer, so **your conversations leave your home**, under their terms. On this route the robot also asks a public time server for the time, so its clock is right when it talks to them. You cannot save it yet. The page says so and the button stays off until a test build shows that their server accepts this firmware.

Before the first switch to Stock the page shows the privacy notice and asks you to press **Confirm**. Cancel changes nothing. Your answer is saved in `robot.toml` under `[stock]` (`consent_at` and `notice_version`), and the page asks again only when the notice text changes.

### Leaving Stock

When you pick another way, the page asks first: **Leave hosted**, with **Cancel** as the default. Then the host asks each robot to leave the Stock route. The robot erases the saved link to M5Stack/Xiaozhi (its address and sign-in), keeps its pairing with your host, shows a notice, and restarts when you tap OK. After that your voice goes where you pointed it.

What we cannot delete: your robot's record in their account, and any voice history their servers already kept. Those live on their servers. Remove the robot in their console and ask them about stored data.

Either way, if the AI cannot be reached the robot falls back to what it can do alone.

## Everything stays yours

The host calls only the addresses you set. With MaiPai Mini AI the one-time model download is listed before you press **Download**. Web search is on by default with the built-in local model and sends recent-fact questions to Wikipedia, Google News or Bing News, or a web search engine (Yahoo, Brave, Startpage or DuckDuckGo); turn it off in **Settings**, **AI**, **Web search** to keep those questions at home.
