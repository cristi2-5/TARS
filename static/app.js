const chatLog = document.getElementById("chat-log");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const micBtn = document.getElementById("mic-btn");
const indicator = document.getElementById("tars-indicator");
const stateLabel = document.getElementById("state-label");
const connValue = document.getElementById("conn-value");

const musicInput = document.getElementById("music-input");
const musicBtn = document.getElementById("music-btn");
const noteInput = document.getElementById("note-input");
const noteBtn = document.getElementById("note-btn");
const actionFeedback = document.getElementById("action-feedback");

// ---------- stare vizuala (idle / listening / thinking / speaking) ----------

function setState(stateName) {
  indicator.className = "tars-indicator state-" + stateName;
  stateLabel.textContent = stateName;
}

function addChatRow(sender, text) {
  const row = document.createElement("div");
  row.className = "chat-row " + sender;

  const tag = document.createElement("span");
  tag.className = "chat-tag";
  tag.textContent = sender === "tars" ? "TARS" : "TU";

  const bubble = document.createElement("p");
  bubble.className = "chat-bubble";
  bubble.textContent = text;

  row.appendChild(tag);
  row.appendChild(bubble);
  chatLog.appendChild(row);
  chatLog.scrollTop = chatLog.scrollHeight;
}

// dupa ce vine raspunsul, aratam "speaking" cateva secunde (proportional cu
// lungimea textului, ca sa simuleze cat vorbeste Piper), apoi revenim la idle
function showSpeakingThenIdle(replyText) {
  setState("speaking");
  const estimatedMs = Math.min(6000, Math.max(1200, replyText.length * 45));
  setTimeout(() => setState("idle"), estimatedMs);
}

// ---------- chat text ----------

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = chatInput.value.trim();
  if (text === "") {
    return;
  }

  addChatRow("user", text);
  chatInput.value = "";
  setState("thinking");

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text }),
    });
    const data = await response.json();

    addChatRow("tars", data.reply);
    showSpeakingThenIdle(data.reply);
  } catch (error) {
    addChatRow("tars", "N-am putut ajunge la server. Verifica daca ruleaza uvicorn.");
    setState("idle");
  }
});

// ---------- microfon ----------

micBtn.addEventListener("click", async () => {
  micBtn.classList.add("active");
  setState("listening");

  try {
    const response = await fetch("/api/listen", { method: "POST" });
    const data = await response.json();

    micBtn.classList.remove("active");

    if (data.transcript === "") {
      setState("idle");
      return;
    }

    addChatRow("user", data.transcript);
    setState("thinking");

    addChatRow("tars", data.reply);
    showSpeakingThenIdle(data.reply);
  } catch (error) {
    micBtn.classList.remove("active");
    addChatRow("tars", "N-am putut ajunge la server pentru ascultare.");
    setState("idle");
  }
});

// ---------- actiuni rapide ----------

musicBtn.addEventListener("click", async () => {
  const query = musicInput.value.trim();
  if (query === "") {
    return;
  }

  actionFeedback.textContent = "se cauta...";
  const response = await fetch("/api/action/music", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query: query }),
  });
  const data = await response.json();
  actionFeedback.textContent = data.result;
});

noteBtn.addEventListener("click", async () => {
  const content = noteInput.value.trim();
  if (content === "") {
    return;
  }

  actionFeedback.textContent = "se salveaza...";
  const response = await fetch("/api/action/notepad", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content: content }),
  });
  const data = await response.json();
  actionFeedback.textContent = data.result;
});

// ---------- status initial + salut ----------

async function loadInitialStatus() {
  try {
    await fetch("/api/status");
    connValue.textContent = "online";
  } catch (error) {
    connValue.textContent = "offline";
    return;
  }

  try {
    const response = await fetch("/api/greeting", { method: "POST" });
    const data = await response.json();
    addChatRow("tars", data.reply);
    showSpeakingThenIdle(data.reply);
  } catch (error) {
    // salutul e un bonus, nu blocam restul aplicatiei daca esueaza
  }
}

// ---------- check-in-uri proactive (idle watcher de pe server) ----------

async function pollForProactiveMessages() {
  try {
    const response = await fetch("/api/poll");
    const data = await response.json();
    for (let i = 0; i < data.messages.length; i++) {
      addChatRow("tars", data.messages[i]);
      showSpeakingThenIdle(data.messages[i]);
    }
  } catch (error) {
    // polling esuat o data nu e grav, incercam iar la urmatorul tick
  }
}

setInterval(pollForProactiveMessages, 5000);

loadInitialStatus();