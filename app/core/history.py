"""Undo/redo history for post-processing operations."""

import copy


class HistoryManager:
    """Stores snapshots of frame data for undo/redo.

    Each post-processing action should call push() before modifying data.
    """

    def __init__(self, max_levels=10):
        self._undo_stack = []
        self._redo_stack = []
        self._max_levels = max_levels

    def push(self, frames):
        """Save current state before a destructive operation."""
        self._undo_stack.append(copy.deepcopy(frames))
        if len(self._undo_stack) > self._max_levels:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def undo(self, current_frames):
        """Undo last operation. Returns previous frames or None."""
        if not self._undo_stack:
            return None
        self._redo_stack.append(copy.deepcopy(current_frames))
        return self._undo_stack.pop()

    def redo(self, current_frames):
        """Redo last undone operation. Returns frames or None."""
        if not self._redo_stack:
            return None
        self._undo_stack.append(copy.deepcopy(current_frames))
        return self._redo_stack.pop()

    @property
    def can_undo(self):
        return len(self._undo_stack) > 0

    @property
    def can_redo(self):
        return len(self._redo_stack) > 0

    def clear(self):
        self._undo_stack.clear()
        self._redo_stack.clear()
