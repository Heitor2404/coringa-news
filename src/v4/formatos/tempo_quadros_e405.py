"""Single Python<->TypeScript temporal contract (P06).

Integer frames are the authority. Seconds exist only for serialization and
are always derived from frames with the same IEEE-754 operation that the
Remotion side performs (``frames / fps``). A serialized time never exceeds
the exact duration, so an exact comparison in TypeScript cannot reject a
value that Python produced from the same frame count.

No tolerance is widened here: a time that does not correspond to an integer
frame count raises instead of being silently snapped.
"""
from __future__ import annotations
import math

FPS = 30
# Maximum distance, in frames, between a float and an integer frame count for
# the float to be considered an exact frame boundary (float noise only).
_RUIDO_QUADROS = 1e-6
# Serialization precision for intermediate keys (microseconds). Intermediate
# keys are interpolation points, not boundaries; the end key is exact.
_CASAS = 6


def quadros(segundos: float, fps: int = FPS) -> int:
    """Exact integer frame count of a duration that must lie on a frame boundary."""
    if type(segundos) not in (int, float) or not math.isfinite(segundos) or segundos < 0:
        raise ValueError('E405-TEMPO-INVALIDO')
    q = segundos * fps
    n = round(q)
    if abs(q - n) > _RUIDO_QUADROS:
        raise ValueError(f'E405-TEMPO-FORA-DO-QUADRO {segundos!r}')
    return int(n)


def segundos(n_quadros: int, fps: int = FPS) -> float:
    """Seconds of an integer frame count, identical to TypeScript ``frames / fps``."""
    if type(n_quadros) is not int or n_quadros < 0:
        raise ValueError('E405-QUADROS-INVALIDOS')
    return n_quadros / fps


def duracao_exata(partes: list[float], fps: int = FPS) -> float:
    """Total duration of frame-aligned parts, normalized to ``frames / fps``.

    A float sum of per-beat durations can drift by one ulp from ``N / fps``;
    the contract uses the frame count, not the drifting sum.
    """
    return segundos(sum(quadros(p, fps) for p in partes), fps)


def serializar(t: float, dur: float) -> float:
    """Serialize an interpolation key time within ``[0, dur]``.

    The last key equals ``dur`` exactly. Intermediate keys are rounded to
    microseconds and clamped so rounding can never cross the end boundary.
    """
    if not (math.isfinite(t) and math.isfinite(dur)) or dur <= 0:
        raise ValueError('E405-TEMPO-INVALIDO')
    if t >= dur or abs(t - dur) <= 1e-9:
        return dur
    return min(max(0.0, round(t, _CASAS)), dur)


def validar_estados_ts(graph: dict, n_quadros: int, fps: int = FPS) -> list[str]:
    """Python mirror of the time checks of ``validateSceneV2`` (SceneGraphCoreE201.ts).

    Used by tests and preflight; it does not replace the TypeScript validator.
    """
    dur = n_quadros / fps
    erros = []
    for a in graph.get('actors', []):
        ks = a.get('states') or []
        for i, k in enumerate(ks):
            t = k.get('t')
            if not isinstance(t, (int, float)) or t < 0 or t > dur + 1e-6 or (i == 0 and t != 0) or (i > 0 and t <= ks[i - 1]['t']):
                erros.append(f"E202-STATE {a.get('id')}[{i}] t={t!r} dur={dur!r}")
                break
    cam = graph.get('camera') or []
    for i, c in enumerate(cam):
        if (i == 0 and c['t'] != 0) or (i > 0 and c['t'] <= cam[i - 1]['t']):
            erros.append(f'E202-CAMERA [{i}]')
            break
    for i, b in enumerate(graph.get('beats') or []):
        if b['t'] < 0 or b['t'] >= dur:
            erros.append(f'E201-BEATS [{i}] t={b["t"]!r}')
            break
    return erros
