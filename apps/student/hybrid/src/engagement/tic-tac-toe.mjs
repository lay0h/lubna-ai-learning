const lines = [
  [0, 1, 2], [3, 4, 5], [6, 7, 8],
  [0, 3, 6], [1, 4, 7], [2, 5, 8],
  [0, 4, 8], [2, 4, 6],
];

/** @typedef {'X' | 'O' | null} Cell */

export function emptyBoard() {
  return Array(9).fill(null);
}

/** @param {Cell[]} board */
export function result(board) {
  const line = lines.find(([a, b, c]) => board[a] && board[a] === board[b] && board[a] === board[c]);
  if (line) return board[line[0]];
  return board.every(Boolean) ? 'draw' : null;
}

/** @param {Cell[]} board @param {number} index @param {boolean} strategic */
export function playRound(board, index, strategic, random = Math.random) {
  if (!Number.isInteger(index) || index < 0 || index >= board.length || board[index] || result(board)) return board;
  const next = [...board];
  next[index] = 'X';
  if (result(next)) return next;
  const options = next.flatMap((cell, position) => cell === null ? [position] : []);
  const decisiveMove = /** @param {'X' | 'O'} mark */ mark => options.find(position => {
    const trial = [...next];
    trial[position] = mark;
    return result(trial) === mark;
  });
  const tacticalMove = strategic ? decisiveMove('O') ?? decisiveMove('X') : undefined;
  next[tacticalMove ?? options[Math.floor(random() * options.length)]] = 'O';
  return next;
}
