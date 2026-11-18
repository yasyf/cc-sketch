import rough from "./rough.js";
import { mount as mountBoard, validate } from "./board.js";

export { validate };

export function mount(host, board, opts = {}) {
  return mountBoard(host, board, { rough, ...opts });
}
