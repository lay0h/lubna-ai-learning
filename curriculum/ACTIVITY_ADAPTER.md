# T03 activity adapter

Activity code runs in the same sandboxed lesson shell and authenticates through the Flutter host. The application registers renderers by manifest `adapter` name, not by lesson ID. FastAPI loads the pinned curriculum version and validates the active membership, scene, revision, item and answer.

## Register an activity

1. Record the team's source revision and asset rights. Add a published lesson and its objective, activity and item IDs to a new immutable curriculum release. Declare the scene that references the activity.
2. Choose an existing answer schema or add a reviewed validation and grading rule in FastAPI first. Never ship correct options, rubric thresholds or unrevealed hints to a component.
3. Export an `ActivityAdapter` and add it to the `adapters` registry in [activity-adapter.tsx](../apps/student/hybrid/src/activity-adapter.tsx). The renderer may wrap existing DOM, CSS, JavaScript or React. Scope activity CSS under its own class. For React return a cleanup function that calls its root's `unmount()`.
4. Add browser tests for keyboard and RTL behavior, error handling, and resume. Test valid and invalid submissions on a disposable database before publishing the node.

## Minimal DOM adapter

This example uses the existing classification schema and approved binary option IDs. Register it under a distinct key only if FastAPI recognizes that key and applies the classification rules. To try it against the existing reference release, substitute it temporarily for the `classification` registry entry.

```tsx
import type { ActivityAdapter } from './activity-adapter';

export const example: ActivityAdapter = {
  mount(root, context) {
    const { initial, state, answer, hint, cue, close } = context;
    const [item] = initial.lesson.items;
    let mounted = true;
    const question = document.createElement('h2');
    question.textContent = item.prompt;
    const feedback = document.createElement('p');
    feedback.setAttribute('role', 'status');
    const saved = state().itemState[item.id];
    feedback.textContent = saved?.lastAnswer ? 'محاولة محفوظة' : '';
    const hints = document.createElement('ul');
    const appendHint = (value: string) => {
      const li = document.createElement('li');
      li.textContent = value;
      hints.append(li);
    };
    saved?.hints.forEach(appendHint);
    const createButton = (text: string, action: () => void) => {
      const element = document.createElement('button');
      element.type = 'button';
      element.textContent = text;
      element.onclick = action;
      return element;
    };
    const options = (initial.lesson.options ?? []).map(option =>
      createButton(option.label, async () => {
        try {
          const result = await answer(item.id, option.id);
          if (mounted) feedback.textContent = result.feedback;
        } catch (error) {
          if (mounted) feedback.textContent = (error as Error).message;
        }
      }),
    );
    const reveal = createButton('أحتاج تلميحًا', async () => {
      try {
        const text = await hint(item.id);
        if (mounted) {
          appendHint(text);
          reveal.disabled = hints.children.length >= item.hintCount;
        }
      } catch (error) {
        if (mounted) feedback.textContent = (error as Error).message;
      }
    });
    reveal.disabled = hints.children.length >= item.hintCount;
    root.replaceChildren(question, ...options, reveal, hints, feedback,
      createButton('رجوع إلى المسار', close));
    cue('challenge');
    return () => {
      mounted = false;
      root.replaceChildren();
    };
  },
};
```

`initial` holds the approved content, pinned release and saved state. `state()` returns the last accepted snapshot after attempts and hints. Store intermediate UI selections in the component. The server records submitted responses, hint reveals, and the current scene. Colour Lab resumes on the last submitted or hinted target and hydrates the saved RGB channels. Arbitrary clicks and unsent slider movements are not recorded.

## Versioned message boundary

The sandbox uses one transferred `MessagePort`. Every command and response includes protocol `version: 1`, the ephemeral channel and a numeric request ID. Commands are `worlds`, `start`, `resume`, `checkpoint`, `answer`, `hint`, `result`, `close` and `exit`.

Flutter resolves the active progress resource itself. It holds sessions and never exposes cookies, bearer tokens, arbitrary network methods or native APIs to renderers. It attaches the current revision and generates a UUID for each new attempt or hint. Retrying the same interrupted submission in the open activity reuses the pending UUID. Reloading hydrates the authoritative state. FastAPI serializes writes, rejects reuse of an event with a different payload or type, and applies only authored scene transitions. Renderers request bounded presentation cues through `cue()`. Grading and completion remain server decisions.

## Team reference implementations

- T02 reuses the original Discovery DOM renderer adapted in this branch, with the classification content and options supplied by the pinned release.
- T06 vendors only the original Colour Lab, its shared controls and pure logic from [T06 commit `ac72243`](https://github.com/lay0h/lubna-ai-learning/tree/ac72243671bfaca91597f0fd1c331f1d5e25d99b/apps/web/src/features/visual-intelligence). The upstream component blob is `6f8f70d699cd1f8fd6f889794d3b9c6e17438d3b`. T03 adds asynchronous answer and hint callbacks plus hydration. The approved targets, channel controls, colour matching tolerance and hint language are preserved. Other T06 screens are outside this integration. Confirm the changes at the component boundary with T06 owners before consolidating the vendored code.
