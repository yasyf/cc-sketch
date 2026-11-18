import type { MapHandle, MountOptions, SystemMap } from './board.js';

export { validate } from './board.js';
export function mount(host: HTMLElement, board: SystemMap, opts?: Omit<MountOptions, 'rough'>): MapHandle;
