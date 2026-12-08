export function createResolutionExplorer(input: {
  levels: readonly number[];
  source: { image: ImageData };
}): { node: HTMLElement; dispose: () => void };
