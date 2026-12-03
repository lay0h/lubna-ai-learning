# System architecture

Proposed boundaries for Sprint 0. The browser hosts Arabic RTL lessons, shared lab components, and the Lubna companion. Backend services will own classroom scope, approved persistence, and results. Shared curriculum, rubrics, and dataset manifests support the labs.

Each lab emits versioned activity evidence for the Adaptive Learning Engine. The engine applies rubric-based mastery rules and teacher limits and records recommendations separately from major transition approvals. CV Engagement Support uses optional browser-side cues where feasible and interaction events. It passes approved support signals to the companion without raw video and keeps the learning path available when the camera is off.

Frameworks, database, model runtimes, and deployment choices are pending team review.
