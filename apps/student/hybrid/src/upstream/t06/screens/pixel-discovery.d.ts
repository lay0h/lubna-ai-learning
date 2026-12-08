export function createPixelDiscoveryScreen(input: {
  lesson: { pixelDiscovery: { zoomLevels: number[] } };
  screen: { dialogue: string[] };
  source: { canvas: HTMLCanvasElement; image: ImageData };
}): { node: HTMLElement; dispose: () => void };
