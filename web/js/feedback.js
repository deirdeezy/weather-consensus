import { uiIcon } from "../icons/weather-icons.js";
import { esc } from "./render.js";

export const feedbackConfig = {
  url: "https://docs.google.com/forms/d/e/1FAIpQLSckpMPjrcifK8lqeobNbX-J3ioBWe3wr_gEweLji1DvEJ6OzA/formResponse",
  entries: {
    name: "entry.612381824", place: "entry.1967734093", accuracy: "entry.1538180007",
    happened: "entry.1130034004", ease: "entry.699804064", best: "entry.1889003658",
    change: "entry.1875668975", broken: "entry.1087965425", app: "entry.2031188280",
    details: "entry.743693432",
  },
};

const topics = ["Forecast accuracy", "Finding my way around", "Something broken", "An idea", "Just my overall thoughts"];

export function feedbackSteps(selected = []) {
  const steps = ["topics"];
  if (selected.includes(topics[0])) steps.push("accuracy");
  if (selected.includes(topics[1]) || selected.includes(topics[4])) steps.push("ease");
  if (selected.includes(topics[2])) steps.push("broken");
  return [...steps, "general", "send"];
}

function place(c) {
  return `${c.placeName} (${c.placeId})`;
}

function details(c) {
  return [
    `Page: ${c.page}`, `Place: ${place(c)}`, `Forecast issued: ${c.issuedAt || "Unavailable"}`,
    `Units: ${c.units}`, `Viewport: ${c.viewport}`, `devicePixelRatio: ${c.pixelRatio}`,
    `Browser: ${c.browser}`, `Local time: ${c.localTime}`, c.build && `Site build: ${c.build}`,
  ].filter(Boolean).join("\n");
}

export function buildFeedbackBody(answers, context) {
  const steps = feedbackSteps(answers.topics);
  const fields = {
    name: answers.name, place: place(context), details: details(context),
    accuracy: [steps.includes("accuracy") && answers.accuracy, `topics: ${answers.topics.join(", ")}`]
      .filter(Boolean).join(" | "),
    best: answers.best, change: answers.change, app: answers.app,
  };
  if (steps.includes("accuracy")) {
    fields.happened = [answers.off?.length && `Off: ${answers.off.join(", ")}.`, answers.happened]
      .filter(Boolean).join(" ");
  }
  if (steps.includes("ease")) fields.ease = [answers.ease, answers.confusing].filter(Boolean).join(" | ");
  if (steps.includes("broken")) fields.broken = answers.broken;
  const body = new URLSearchParams();
  for (const [key, value] of Object.entries(fields)) {
    if (value) body.set(feedbackConfig.entries[key], value);
  }
  return body;
}

export function sendFeedback({answers, context}, post = fetch) {
  return post(feedbackConfig.url, {
    method: "POST", mode: "no-cors", credentials: "omit", referrerPolicy: "no-referrer",
    body: buildFeedbackBody(answers, context),
  });
}

function questions(step, answers, context) {
  function text(key, label, short = false, placeholder = "") {
    const value = esc(answers[key]);
    return `<label class="feedback-field">${label}${short
      ? `<input type="text" name="${key}" value="${value}" autocomplete="off">`
      : `<textarea name="${key}" rows="3" autocomplete="off" placeholder="${placeholder}">${value}</textarea>`}</label>`;
  }

  function choices(key, title, options, multiple = false) {
    const selected = multiple ? answers[key] ?? [] : [answers[key]];
    return `<fieldset><legend>${title}</legend><div class="feedback-options">${options.map(value =>
      `<label><input type="${multiple ? "checkbox" : "radio"}" name="${key}" value="${esc(value)}"${selected.includes(value) ? " checked" : ""}>
        <span>${key === "ease" ? ({"1": "1 Hard", "5": "5 Easy"}[value] ?? value) : value}</span></label>`
    ).join("")}</div></fieldset>`;
  }

  switch (step) {
    case "topics":
      return choices("topics", "What are you telling us about?", topics, true);
    case "accuracy":
      return choices("accuracy", "How close was the forecast to what actually happened?",
        ["Spot on", "Close", "A bit off", "Way off", "Didn't check yet"]) +
        choices("off", "What was off?", ["Temperature", "Rain or snow", "Sun and cloud", "Wind", "Timing", "Something else"], true) +
        text("happened", "What did it say, and what happened instead?", false, "Said dry Tuesday afternoon, it rained from 2 PM");
    case "ease":
      return choices("ease", "How easy was it to find what you wanted?", ["1", "2", "3", "4", "5"]) +
        text("confusing", "Anything confusing or hard to find?");
    case "broken":
      return text("broken", "What happened? What were you trying to do?");
    case "general":
      return text("best", "Best thing about it") + text("change", "One thing you'd change") +
        text("app", "What weather app do you use now?", true);
    case "send":
      return text("name", "Your first name (optional)", true) +
        `<details><summary>We'll also send: place, page, screen size, browser, time, forecast time <span>Show</span><span>Hide</span></summary>
          <pre>${esc(details(context))}</pre></details>`;
  }
}

export function feedbackProgress(steps, step) {
  return `<div class="feedback-dots" role="img" aria-label="Step ${step + 1} of ${steps.length}">
    ${steps.map((_, i) => `<i class="${i <= step ? "active" : ""}"></i>`).join("")}</div>`;
}

export function renderFeedback({answers, context, step, sent, error}) {
  const steps = feedbackSteps(answers?.topics);
  const current = steps[step];
  const action = sent ? "close-modal" : current === "send" ? "feedback-send" : "feedback-next";
  const label = sent ? "Close" : current === "send" ? "Send feedback" : "Next";
  const disabled = current === "topics" && !answers.topics?.length;
  return `<div class="modal-backdrop" data-action="close-modal">
    <div class="modal-sheet feedback-sheet" role="dialog" aria-modal="true" aria-labelledby="modal-title">
      <div class="modal-head">
        <h3 id="modal-title" tabindex="-1">Feedback</h3>
        ${sent ? "" : feedbackProgress(steps, step)}
        <button type="button" class="modal-close-btn" data-action="close-modal" aria-label="Close">${uiIcon("close", 18)}</button>
      </div>
      <div class="modal-body">${sent
        ? "<p>Thanks! Every reply is read by the team. Not every idea will make it in, but all of them are considered.</p>"
        : questions(current, answers, context)}
        ${error ? '<p role="alert">Couldn\'t send. Check your connection and try again.</p>' : ""}
      </div>
      <div class="modal-foot">
        ${!sent && step ? '<button type="button" class="modal-done-btn" data-action="feedback-back">Back</button>' : ""}
        <button type="button" class="modal-done-btn" data-action="${action}"${disabled ? " disabled" : ""}>${label}</button>
      </div>
    </div>
  </div>`;
}
