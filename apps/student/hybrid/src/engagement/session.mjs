export const cooldownMs = 7 * 60_000;

export class SupportSession {
  constructor(clock = () => performance.now()) {
    this.clock = clock;
    this.nextNotification = 0;
    this.end();
  }

  start() {
    this.started = true;
  }

  end() {
    this.started = false;
    this.hintRequests = 0;
  }

  notify(available) {
    const now = this.clock();
    if (!this.started || !available || now < this.nextNotification) return false;
    this.nextNotification = now + cooldownMs;
    return true;
  }

  hintRequested(available) {
    if (!this.started || !available || this.clock() < this.nextNotification) return false;
    this.hintRequests++;
    if (this.hintRequests < 2) return false;
    this.hintRequests = 0;
    return this.notify(true);
  }
}
