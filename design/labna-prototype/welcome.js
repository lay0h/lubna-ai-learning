const stage = document.querySelector(".stage");
const welcome = stage.closest(".welcome");
const startPanel = document.getElementById("start-panel");
const rolePanel = document.getElementById("role-panel");
const roleBack = document.querySelector(".role-back");
const language = document.querySelector(".language");
let settleCompanion;

function isRoleScreen() {
  return location.hash === "#Roles";
}

for (const link of rolePanel.querySelectorAll("[data-role]")) {
  const accessRoot = link.dataset.role === "teacher"
    ? import.meta.env.VITE_LABNA_TEACHER_ACCESS_ROOT || import.meta.env.VITE_LABNA_ACCESS_ROOT
    : import.meta.env.VITE_LABNA_ACCESS_ROOT;
  if (accessRoot) {
    const destination = new URL(accessRoot, location.href);
    destination.searchParams.set("role", link.dataset.role);
    link.href = destination.href;
  }
}

function showCurrentScreen(focusHeading = false) {
  const choosingRole = isRoleScreen();
  const changedScreen = rolePanel.hidden === choosingRole;
  welcome.dataset.screen = choosingRole ? "roles" : "welcome";
  startPanel.hidden = choosingRole;
  rolePanel.hidden = !choosingRole;
  roleBack.hidden = !choosingRole;
  language.hidden = choosingRole;
  const heading = document.getElementById(choosingRole ? "role-title" : "welcome-title");
  welcome.setAttribute("aria-labelledby", heading.id);
  if (focusHeading) {
    heading.focus({ preventScroll: true });
    window.scrollTo(0, 0);
    if (changedScreen) settleCompanion?.();
  }
}

showCurrentScreen();
window.addEventListener("hashchange", () => showCurrentScreen(true));
loadCompanion();

function playEntrance(companion) {
  const bounds = companion.getBoundingClientRect();
  const screenTop = companion.closest(".welcome").getBoundingClientRect().top;
  const peekY = screenTop - bounds.top - bounds.height * .45;
  const pose = (x, y, angle) => `translate(${x}%, ${y}px) rotate(${angle}deg)`;

  return companion.animate([
    { transform: pose(6, peekY - 33, -180), offset: 0, easing: "ease-out" },
    { transform: pose(6, peekY, -180), offset: .17 },
    {
      transform: pose(6, peekY, -180),
      offset: .24,
      easing: "cubic-bezier(.36, .13, .28, 1)",
    },
    { transform: pose(0, 3, 0), offset: .87, easing: "ease-out" },
    { transform: pose(0, -5, 0), offset: .94, easing: "ease-in-out" },
    { transform: pose(0, 0, 0), offset: 1 },
  ], { duration: 2050, iterations: 1 });
}

async function loadCompanion() {
  const companion = stage.querySelector(".companion");
  const target = companion.querySelector("button");
  const visual = target.querySelector("canvas");
  const greeting = stage.querySelector(".greeting");
  const announcement = stage.querySelector("[role=status]");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const idleDelay = 3200;
  let idleTimer;
  let entrance;
  let reaction;
  let bubbleReaction;

  target.disabled = true;
  companion.style.visibility = "hidden";
  companion.hidden = false;
  try {
    const { drawCompanion } = await import("./companion-model.js");
    await drawCompanion(visual);
  } catch {
    companion.hidden = true;
    return;
  }

  function pauseIdle() {
    clearTimeout(idleTimer);
    companion.classList.remove("is-idle");
  }

  function scheduleIdle() {
    pauseIdle();
    if (!motion.matches && !isRoleScreen()) {
      idleTimer = setTimeout(() => companion.classList.add("is-idle"), idleDelay);
    }
  }

  function resetLean() {
    for (const prop of ["--lean-x", "--lean-y", "--tilt"]) {
      target.style.removeProperty(prop);
    }
  }

  stage.addEventListener("pointermove", (event) => {
    if (motion.matches || target.disabled) return;
    const area = stage.getBoundingClientRect();
    const x = (event.clientX - area.left) / area.width - .5;
    const y = (event.clientY - area.top) / area.height - .5;
    target.style.setProperty("--lean-x", `${x * 13}px`);
    target.style.setProperty("--lean-y", `${y * 7}px`);
    target.style.setProperty("--tilt", `${x * 8}deg`);
    scheduleIdle();
  });
  stage.addEventListener("pointerleave", resetLean);
  stage.addEventListener("pointerup", (event) => {
    if (event.pointerType === "touch") resetLean();
  });
  stage.addEventListener("pointercancel", resetLean);

  target.addEventListener("click", () => {
    scheduleIdle();
    announcement.textContent = "";
    requestAnimationFrame(() => { announcement.textContent = greeting.textContent; });
    if (motion.matches) return;
    reaction?.cancel();
    bubbleReaction?.cancel();
    reaction = visual.animate([
      { transform: "none" },
      { transform: "translateY(3px) scale(1.04, .95)", offset: .18 },
      { transform: "translateY(-11px) scale(.97, 1.035) rotate(-3deg)", offset: .52 },
      { transform: "translateY(1px) rotate(1.5deg)", offset: .82 },
      { transform: "none" },
    ], { duration: 520, easing: "ease-in-out" });
    bubbleReaction = greeting.animate([
      { transform: "translateY(0)", opacity: .55 },
      { transform: "translateY(-5px)", opacity: 1, offset: .38 },
      { transform: "translateY(0)", opacity: 1 },
    ], { duration: 460, easing: "ease-out" });
  });

  motion.addEventListener("change", () => {
    if (motion.matches) {
      settleCompanion();
    } else {
      scheduleIdle();
    }
  });

  settleCompanion = () => {
    entrance?.cancel();
    entrance = undefined;
    reaction?.cancel();
    bubbleReaction?.cancel();
    resetLean();
    target.disabled = isRoleScreen();
    scheduleIdle();
  };

  const arrival = !motion.matches && !isRoleScreen() ? playEntrance(companion) : null;
  companion.style.removeProperty("visibility");
  if (arrival) {
    entrance = arrival;
    arrival.finished.then(() => {
      if (entrance === arrival) settleCompanion();
    }, () => {});
  } else {
    settleCompanion();
  }
}
