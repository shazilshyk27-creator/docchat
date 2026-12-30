const $ = (id) => document.getElementById(id);

// Text always goes in through textContent, so a PDF can never inject HTML.
function make(tag, text = "", className = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = className;
  return el;
}

async function api(path, options) {
  const res = await fetch(path, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "Something went wrong.");
  }
  return body;
}

function showFiles(files) {
  $("files").replaceChildren(...files.map((name) => {
    const item = make("li");
    const remove = make("button", "Remove");
    remove.setAttribute("aria-label", `Remove ${name}`);
    remove.onclick = async () => {
      try {
        const url = `/api/documents?file=${encodeURIComponent(name)}`;
        showFiles((await api(url, { method: "DELETE" })).files);
      } catch (err) {
        $("status").textContent = err.message;
      }
    };
    item.append(make("span", name), remove);
    return item;
  }));
}

async function refreshFiles() {
  showFiles((await api("/api/documents")).files);
}

$("file").onchange = async (event) => {
  const files = [...event.target.files];
  const problems = [];
  for (const file of files) {
    $("status").textContent = `Reading ${file.name}…`;
    const form = new FormData();
    form.append("file", file);
    try {
      await api("/api/documents", { method: "POST", body: form });
    } catch (err) {
      problems.push(`${file.name}: ${err.message}`);
    }
  }
  event.target.value = "";
  $("status").textContent = problems.join(" ") || "Ready for questions.";
  refreshFiles().catch((err) => { $("status").textContent = err.message; });
};

function showAnswer(box, { answer, sources }) {
  const cards = new Map(sources.map((source) => {
    const card = make("details");
    card.append(
      make("summary", `[${source.id}] ${source.file}, page ${source.page}`),
      make("p", source.text),
    );
    return [String(source.id), card];
  }));

  // Turn each [1] in the answer into a button that opens its source.
  box.replaceChildren(...answer.split(/(\[\d+\])/).map((part) => {
    const id = part.match(/^\[(\d+)\]$/)?.[1];
    if (!cards.has(id)) return document.createTextNode(part);
    const button = make("button", id);
    button.setAttribute("aria-label", `Show source ${id}`);
    button.onclick = () => {
      cards.get(id).open = true;
      cards.get(id).scrollIntoView({ behavior: "smooth", block: "nearest" });
    };
    return button;
  }));
  box.after(...cards.values());
}

$("ask").onsubmit = async (event) => {
  event.preventDefault();
  const question = $("question").value.trim();
  if (!question) return;
  const button = event.target.querySelector("button");
  const box = make("div", "Searching your documents…", "answer");
  $("empty")?.remove();
  $("chat").append(make("p", question, "question"), box);
  box.scrollIntoView({ block: "end" });
  $("question").value = "";
  button.disabled = true;
  try {
    showAnswer(box, await api("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    }));
  } catch (err) {
    box.textContent = err.message;
    box.classList.add("error");
  } finally {
    button.disabled = false;
  }
};

refreshFiles().catch((err) => { $("status").textContent = err.message; });
