import { useCallback, useRef, useState } from "react";
import { CircleDot } from "lucide-react";

const MAX_OFFSET = 36;
const DEAD_ZONE = 0.22;
const AXIS_ZONE = 0.34;
const MOVE_DURATION = 0.07;
const PULSE_INTERVAL = 90;

function clampVector(x, y) {
  const distance = Math.hypot(x, y);
  if (distance <= MAX_OFFSET) {
    return { x, y };
  }
  const scale = MAX_OFFSET / distance;
  return { x: x * scale, y: y * scale };
}

function directionFromVector(x, y) {
  const nx = x / MAX_OFFSET;
  const ny = y / MAX_OFFSET;

  if (Math.hypot(nx, ny) < DEAD_ZONE) {
    return null;
  }

  const vertical = ny < -AXIS_ZONE ? "up" : ny > AXIS_ZONE ? "down" : "";
  const horizontal = nx < -AXIS_ZONE ? "left" : nx > AXIS_ZONE ? "right" : "";

  if (vertical && horizontal) {
    return `${vertical}_${horizontal}`;
  }
  return vertical || horizontal || null;
}

export default function PTZControls({ disabled, onPulse, onStop }) {
  const shellRef = useRef(null);
  const activePointer = useRef(null);
  const lastPulse = useRef({ direction: null, time: 0 });
  const activeDirection = useRef(null);
  const [knob, setKnob] = useState({ x: 0, y: 0, active: false });

  const firePulse = useCallback(
    (direction, duration = MOVE_DURATION, force = false) => {
      if (disabled || !direction) {
        return;
      }

      const now = window.performance.now();
      const canSend =
        force ||
        direction !== lastPulse.current.direction ||
        now - lastPulse.current.time >= PULSE_INTERVAL;

      if (!canSend) {
        return;
      }

      lastPulse.current = { direction, time: now };
      activeDirection.current = direction;
      onPulse(direction, duration);
    },
    [disabled, onPulse],
  );

  const updateFromPointer = useCallback(
    (event, force = false) => {
      const shell = shellRef.current;
      if (!shell) {
        return;
      }

      const rect = shell.getBoundingClientRect();
      const x = event.clientX - rect.left - rect.width / 2;
      const y = event.clientY - rect.top - rect.height / 2;
      const next = clampVector(x, y);
      const direction = directionFromVector(next.x, next.y);

      setKnob({ ...next, active: true });
      if (!direction && activeDirection.current) {
        activeDirection.current = null;
        lastPulse.current = { direction: null, time: 0 };
        onStop?.();
        return;
      }
      firePulse(direction, MOVE_DURATION, force);
    },
    [firePulse, onStop],
  );

  function handlePointerDown(event) {
    event.preventDefault();
    event.stopPropagation();
    if (disabled) {
      return;
    }
    activePointer.current = event.pointerId;
    event.currentTarget.setPointerCapture?.(event.pointerId);
    updateFromPointer(event, true);
  }

  function handlePointerMove(event) {
    if (activePointer.current !== event.pointerId) {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    updateFromPointer(event);
  }

  function resetJoystick(event) {
    event.preventDefault();
    event.stopPropagation();
    const hadPointer = activePointer.current !== null;
    if (activePointer.current !== null) {
      event.currentTarget.releasePointerCapture?.(activePointer.current);
    }
    activePointer.current = null;
    lastPulse.current = { direction: null, time: 0 };
    activeDirection.current = null;
    setKnob({ x: 0, y: 0, active: false });
    if (hadPointer) {
      onStop?.();
    }
  }

  return (
    <div className="ptz-panel" onClick={(event) => event.stopPropagation()}>
      <div
        ref={shellRef}
        className={knob.active ? "joystick-shell active" : "joystick-shell"}
        role="button"
        tabIndex={disabled ? -1 : 0}
        aria-label="Joystick PTZ"
        title="Joystick PTZ"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={resetJoystick}
        onPointerCancel={resetJoystick}
        onPointerLeave={(event) => {
          if (activePointer.current === event.pointerId) {
            resetJoystick(event);
          }
        }}
        onContextMenu={(event) => event.preventDefault()}
      >
        <span className="joystick-axis horizontal" />
        <span className="joystick-axis vertical" />
        <span className="joystick-center" />
        <span
          className="joystick-knob"
          style={{
            transform: `translate(calc(-50% + ${knob.x}px), calc(-50% + ${knob.y}px))`,
          }}
        >
          <CircleDot size={22} />
        </span>
      </div>
    </div>
  );
}
