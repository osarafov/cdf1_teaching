"""
Geometry basics -- reusable Rhino.Geometry functions for Grasshopper.

Adding a new function with Copilot
-----------------------------------
1. Open this file and select this chat model, then ask Copilot something like:
   "Add a function here, all in Rhino geometry, that builds a <your shape/idea>.
   Follow the same style as create_cone / create_fractal_tree (defaults for
   optional inputs, a docstring listing params, return a Rhino.Geometry object)."
2. Once the function is added, ask Copilot:
   "Give me the Python code to use this function in a Grasshopper GHPython 3
   component, importing it from computational_design_and_fabrication."
3. Copy the snippet Copilot gives you into a GHPython component, wire up the
   inputs as sliders/panels, and set the output variable (e.g. `a`).
"""

import math
import random
import System
import System.Drawing as sd
import Rhino.Geometry as rg

def create_fractal_tree(
    base_point=None,
    base_plane=None,
    length=10.0,
    angle=25.0,
    length_factor=0.7,
    depth=8,
    branch_count=2,
):
    """
    Build a fractal (recursively branching) tree as a list of line segments.

    base_point    : Rhino.Geometry.Point3d -- start point of the trunk
    base_plane    : Rhino.Geometry.Plane   -- plane whose YAxis is the trunk
                     direction and ZAxis is the branching rotation axis
    length        : float -- trunk length
    angle         : float -- angle in degrees between sibling branches
    length_factor : float -- length multiplier applied at each new generation
    depth         : int   -- number of recursive branching generations
    branch_count  : int   -- number of branches spawned at each node

    Returns a list of Rhino.Geometry.Line.
    """
    if base_point is None:
        base_point = rg.Point3d(0, 0, 0)
    if base_plane is None:
        base_plane = rg.Plane.WorldXY

    lines = []

    def _grow(start, direction, branch_length, remaining_depth):
        if remaining_depth <= 0 or branch_length <= 1e-6:
            return

        end = start + direction * branch_length
        lines.append(rg.Line(start, end))

        if branch_count <= 1:
            offsets = [0.0]
        else:
            span = angle * (branch_count - 1)
            offsets = [-span / 2.0 + i * angle for i in range(branch_count)]

        for offset in offsets:
            rotated_direction = rg.Vector3d(direction)
            rotated_direction.Rotate(math.radians(offset), base_plane.ZAxis)
            _grow(end, rotated_direction, branch_length * length_factor, remaining_depth - 1)

    _grow(base_point, base_plane.YAxis, length, depth)

    return lines


def create_crochet_pseudosphere(
    rounds=4,
    first_round=12,
    increase=3,
    base_chain=4,
    stitch_width=1.0,
    stitch_height=2.0,
    iterations=150,
    seed=1,
    max_stitches=1500,
):
    """Build a crocheted hyperbolic form ("pseudosphere") as a mesh.

    The function follows the crochet pattern step by step:
      1. a small ring made of chain stitches,
      2. a first round of double crochets into the ring,
      3. more rounds, where every stitch gets `increase` new stitches.

    Each stitch is one mesh vertex. After every new round the stitches are
    relaxed like small springs: a stitch wants to keep its width and its
    height, and two stitches cannot be in the same place. Each round has more
    stitches than a flat circle has room for, so the surface has to ruffle.

    Params:
        rounds (int): Number of rounds worked into the ring. Default 4.
            Stitch count is multiplied by `increase` every round, so keep
            this low (5 rounds with increase 3 is already 972 stitches).
        first_round (int): Stitches in the first round. Default 12.
        increase (int): New stitches worked into each stitch. Default 3.
            1 gives a tube, 2 gives soft ruffles, 3 gives dense ruffles.
        base_chain (int): Chain stitches in the starting ring. Default 4.
            Only sets the size of the hole in the middle.
        stitch_width (float): Width of one stitch. Default 1.0.
        stitch_height (float): Height of one round. Default 2.0
            (a double crochet is about twice as tall as it is wide).
        iterations (int): Relaxation steps after each round. Default 150.
            More steps give a smoother result but take longer.
        seed (int): Seed for the small random offsets that let the surface
            ruffle. Same seed gives the same shape. Default 1.
        max_stitches (int): Safety limit on stitches in a single round.
            Rounds that would exceed it are skipped, so the form stops
            growing instead of freezing Rhino. Default 1500.

    Returns:
        Rhino.Geometry.Mesh: The crocheted surface. Each vertex is the top
        of one stitch, each ring of vertices is one round.
    """
    rng = random.Random(seed)

    points = []    # [x, y, z] of every stitch
    fixed = []     # True for stitches that must not move (the starting ring)
    springs = []   # (i, j, rest_length, stiffness)
    linked = set() # pairs joined by a spring, these are skipped in collision
    faces = []     # (a, b, c) vertex indices

    def add_spring(i, j, rest, stiffness):
        springs.append((i, j, rest, stiffness))
        linked.add((min(i, j), max(i, j)))

    # ------------------------------------------------------------------
    # 1 + 2. Starting ring (the joined chain). It stays fixed at the origin.
    # ------------------------------------------------------------------
    ring_radius = base_chain * stitch_width / (2.0 * math.pi)
    ring = []
    for i in range(first_round):
        angle = 2.0 * math.pi * i / first_round
        points.append([ring_radius * math.cos(angle),
                       ring_radius * math.sin(angle),
                       0.0])
        fixed.append(True)
        ring.append(i)

    # ------------------------------------------------------------------
    # Relaxation: springs keep stitch sizes, collisions keep stitches apart.
    # ------------------------------------------------------------------
    collision_distance = 0.9 * stitch_width

    def relax(steps):
        for _ in range(steps):
            # springs
            for i, j, rest, stiffness in springs:
                a = points[i]
                b = points[j]
                dx = b[0] - a[0]
                dy = b[1] - a[1]
                dz = b[2] - a[2]
                length = math.sqrt(dx * dx + dy * dy + dz * dz)
                if length < 1e-9:
                    continue
                move = stiffness * (length - rest) / length
                if fixed[i] and fixed[j]:
                    continue
                if fixed[i]:
                    b[0] -= dx * move
                    b[1] -= dy * move
                    b[2] -= dz * move
                elif fixed[j]:
                    a[0] += dx * move
                    a[1] += dy * move
                    a[2] += dz * move
                else:
                    move *= 0.5
                    a[0] += dx * move
                    a[1] += dy * move
                    a[2] += dz * move
                    b[0] -= dx * move
                    b[1] -= dy * move
                    b[2] -= dz * move

            # collisions: sort stitches into a grid, compare only neighbours
            cell = collision_distance
            grid = {}
            for index, p in enumerate(points):
                key = (int(math.floor(p[0] / cell)),
                       int(math.floor(p[1] / cell)),
                       int(math.floor(p[2] / cell)))
                grid.setdefault(key, []).append(index)

            for (cx, cy, cz), members in grid.items():
                for ox in (-1, 0, 1):
                    for oy in (-1, 0, 1):
                        for oz in (-1, 0, 1):
                            others = grid.get((cx + ox, cy + oy, cz + oz))
                            if not others:
                                continue
                            for i in members:
                                for j in others:
                                    if j <= i:
                                        continue
                                    if fixed[i] and fixed[j]:
                                        continue
                                    if (i, j) in linked:
                                        continue
                                    a = points[i]
                                    b = points[j]
                                    dx = b[0] - a[0]
                                    dy = b[1] - a[1]
                                    dz = b[2] - a[2]
                                    d2 = dx * dx + dy * dy + dz * dz
                                    if d2 >= cell * cell or d2 < 1e-12:
                                        continue
                                    dist = math.sqrt(d2)
                                    push = (cell - dist) / dist
                                    if fixed[i]:
                                        b[0] += dx * push
                                        b[1] += dy * push
                                        b[2] += dz * push
                                    elif fixed[j]:
                                        a[0] -= dx * push
                                        a[1] -= dy * push
                                        a[2] -= dz * push
                                    else:
                                        push *= 0.5
                                        a[0] -= dx * push
                                        a[1] -= dy * push
                                        a[2] -= dz * push
                                        b[0] += dx * push
                                        b[1] += dy * push
                                        b[2] += dz * push

    # ------------------------------------------------------------------
    # 3 + 4. Work the rounds. Round 1 puts one stitch on each ring position,
    # every later round puts `increase` stitches into each stitch.
    # ------------------------------------------------------------------
    for round_index in range(rounds):
        per_stitch = 1 if round_index == 0 else increase
        if len(ring) * per_stitch > max_stitches:
            break  # next round would be too big, stop at the last one that fits
        new_ring = []
        children_of = []

        for parent in ring:
            p = points[parent]

            # growth direction: continue the line from grandparent to parent
            if parent in grow_from:
                g = points[grow_from[parent]]
                direction = [p[0] - g[0], p[1] - g[1], p[2] - g[2]]
            else:
                direction = [p[0], p[1], 0.0]
            size = math.sqrt(sum(c * c for c in direction)) or 1.0
            direction = [c / size for c in direction]

            children = []
            for _ in range(per_stitch):
                jitter = 0.3 * stitch_width
                points.append([
                    p[0] + direction[0] * stitch_height + rng.uniform(-jitter, jitter),
                    p[1] + direction[1] * stitch_height + rng.uniform(-jitter, jitter),
                    p[2] + direction[2] * stitch_height + rng.uniform(-jitter, jitter),
                ])
                fixed.append(False)
                child = len(points) - 1
                grow_from[child] = parent
                children.append(child)
                new_ring.append(child)
                # the post of the stitch
                add_spring(parent, child, stitch_height, 1.0)
            children_of.append(children)

        count = len(new_ring)
        for k in range(count):
            # top of the round: every stitch is one stitch_width wide
            add_spring(new_ring[k], new_ring[(k + 1) % count], stitch_width, 1.0)
            # weak spring to the stitch after next, keeps the round smooth
            if count > 4:
                add_spring(new_ring[k], new_ring[(k + 2) % count],
                           2.0 * stitch_width, 0.15)

        # faces between the old round and the new round
        parents = len(ring)
        for j in range(parents):
            children = children_of[j]
            next_parent = ring[(j + 1) % parents]
            next_child = children_of[(j + 1) % parents][0]
            for k in range(len(children) - 1):
                faces.append((ring[j], children[k], children[k + 1]))
            faces.append((ring[j], children[-1], next_child))
            faces.append((ring[j], next_child, next_parent))

        ring = new_ring
        relax(iterations)

    # ------------------------------------------------------------------
    # Build the Rhino mesh
    # ------------------------------------------------------------------
    mesh = rg.Mesh()
    for p in points:
        mesh.Vertices.Add(p[0], p[1], p[2])
    for a, b, c in faces:
        mesh.Faces.AddFace(a, b, c)
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    return mesh

def create_crochet_hyperbolic_surface(
    curve=None,
    rounds=4,
    first_round=12,
    increase=3,
    height_multiplier=1.0,
    iterations=150,
    seed=1,
    max_stitches=1500,
):
    """Build a crocheted surface from a Grasshopper input curve.

    Params:
        curve (Rhino.Geometry.Curve): Open or closed input curve.
        rounds (int): Number of generated rounds. Default 4.
        first_round (int): Number of vertices placed on the input curve.
        increase (int): New stitches worked into each stitch. Default 3.
        height_multiplier (float): Multiply the stitch width after every
            generated round. Stitch height is always twice the current width.
            Default 1.0; below 1.0 shrinks stitches and above 1.0 grows them.
        iterations (int): Relaxation steps after each round. Default 150.
            More steps give a smoother result but take longer.
        seed (int): Seed for the small random offsets that let the surface
            ruffle. Same seed gives the same shape. Default 1.
        max_stitches (int): Safety limit on stitches in a generated round.
            Default 1500.

    Returns:
        Rhino.Geometry.Mesh: The crocheted surface. Rings remain open or
        closed according to the input curve.
    """
    if curve is None:
        raise ValueError("curve must be an open or closed Rhino.Geometry.Curve")
    if not curve.IsValid:
        raise ValueError("curve must be a valid Rhino.Geometry.Curve")
    if not isinstance(first_round, int) or first_round < 2:
        raise ValueError("first_round must be at least 2")
    if not isinstance(increase, int) or increase < 1:
        raise ValueError("increase must be at least 1")
    if not isinstance(rounds, int) or rounds < 0:
        raise ValueError("rounds must be a non-negative integer")
    if not isinstance(iterations, int) or iterations < 0:
        raise ValueError("iterations must be a non-negative integer")
    if not isinstance(max_stitches, int) or max_stitches < 1:
        raise ValueError("max_stitches must be a positive integer")

    if height_multiplier is None:
        height_multiplier = 1.0
    if hasattr(height_multiplier, "Value"):
        height_multiplier = height_multiplier.Value
    if isinstance(height_multiplier, (list, tuple)):
        if len(height_multiplier) == 0:
            height_multiplier = 1.0
        else:
            height_multiplier = height_multiplier[0]
    try:
        height_multiplier = float(height_multiplier)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("height_multiplier must be a positive number")
    if not math.isfinite(height_multiplier) or height_multiplier <= 0:
        raise ValueError("height_multiplier must be a positive number")

    curve_length = curve.GetLength()
    if curve_length <= 1e-9:
        raise ValueError("curve must have a non-zero length")

    closed = curve.IsClosed
    def point_at_distance(distance):
        return curve.PointAtLength(
            max(0.0, min(curve_length, distance))
        )

    def point_at_wrapped_distance(distance):
        return curve.PointAtLength(distance % curve_length)

    def chord_length(first_distance, second_distance, wrap=False):
        first_point = (
            point_at_wrapped_distance(first_distance)
            if wrap else point_at_distance(first_distance)
        )
        second_point = (
            point_at_wrapped_distance(second_distance)
            if wrap else point_at_distance(second_distance)
        )
        return first_point.DistanceTo(second_point)

    def curve_distances():
        segment_count = first_round if closed else first_round - 1
        distances = [
            curve_length * index / segment_count
            for index in range(first_round)
        ]

        for _ in range(30):
            previous = distances[:]
            for index in range(1, first_round - (0 if closed else 1)):
                previous_distance = (
                    distances[index - 1] if index > 0 else 0.0
                )
                next_distance = (
                    distances[(index + 1) % first_round]
                    if closed else distances[index + 1]
                )
                if closed and next_distance <= previous_distance:
                    next_distance += curve_length

                low = previous_distance
                high = next_distance
                for _ in range(20):
                    left = low + (high - low) / 3.0
                    right = high - (high - low) / 3.0
                    left_cost = (
                        chord_length(previous_distance, left, closed)
                        - chord_length(left, next_distance, closed)
                    ) ** 2
                    right_cost = (
                        chord_length(previous_distance, right, closed)
                        - chord_length(right, next_distance, closed)
                    ) ** 2
                    if left_cost < right_cost:
                        high = right
                    else:
                        low = left
                distances[index] = (low + high) / 2.0

            if max(
                abs(a - b) for a, b in zip(distances, previous)
            ) < curve_length * 1e-8:
                break

        return distances

    sampled_distances = curve_distances()
    sampled_curve_points = [
        point_at_wrapped_distance(distance) if closed
        else point_at_distance(distance)
        for distance in sampled_distances
    ]
    stitch_width = sum(
        sampled_curve_points[index].DistanceTo(
            sampled_curve_points[(index + 1) % first_round]
        )
        for index in range(first_round if closed else first_round - 1)
    ) / (first_round if closed else first_round - 1)
    if stitch_width <= 1e-9:
        raise ValueError("curve must produce non-zero stitch spacing")
    stitch_height = 2.0 * stitch_width

    def unit(vector):
        length = math.sqrt(sum(component * component for component in vector))
        if length <= 1e-12:
            raise ValueError("curve contains a zero-length tangent")
        return [component / length for component in vector]

    def dot(first, second):
        return sum(a * b for a, b in zip(first, second))

    def cross(first, second):
        return [
            first[1] * second[2] - first[2] * second[1],
            first[2] * second[0] - first[0] * second[2],
            first[0] * second[1] - first[1] * second[0],
        ]

    def subtract(first, second):
        return [a - b for a, b in zip(first, second)]

    def scale(vector, factor):
        return [component * factor for component in vector]

    tangents = []
    for index in range(first_round):
        previous = sampled_curve_points[index - 1] if (
            closed or index > 0
        ) else sampled_curve_points[index]
        following = sampled_curve_points[(index + 1) % first_round] if (
            closed or index < first_round - 1
        ) else sampled_curve_points[index]
        tangents.append(unit([
            following.X - previous.X,
            following.Y - previous.Y,
            following.Z - previous.Z,
        ]))

    reference = [0.0, 0.0, 1.0]
    if abs(dot(tangents[0], reference)) > 0.95:
        reference = [1.0, 0.0, 0.0]
    normals = [
        unit(cross(reference, tangents[0]))
    ]
    for tangent in tangents[1:]:
        normal = subtract(normals[-1],
                          scale(tangent, dot(normals[-1], tangent)))
        if dot(normal, normal) <= 1e-12:
            normal = cross(tangent, tangents[0])
        normals.append(unit(normal))

    curve_center = [
        sum(point.X for point in sampled_curve_points) / first_round,
        sum(point.Y for point in sampled_curve_points) / first_round,
        sum(point.Z for point in sampled_curve_points) / first_round,
    ]

    rng = random.Random(seed)

    points = []    # [x, y, z] of every stitch
    fixed = []     # True for stitches that must not move (the starting ring)
    growth_directions = []
    springs = []   # (i, j, rest_length, stiffness)
    linked = set() # pairs joined by a spring, these are skipped in collision
    faces = []     # (a, b, c) vertex indices

    def add_spring(i, j, rest, stiffness):
        springs.append((i, j, rest, stiffness))
        linked.add((min(i, j), max(i, j)))

    # ------------------------------------------------------------------
    # The input curve is the starting ring. It stays fixed.
    # ------------------------------------------------------------------
    ring = []
    for point, tangent, normal in zip(
        sampled_curve_points, tangents, normals
    ):
        points.append([point.X, point.Y, point.Z])
        fixed.append(True)
        ring.append(len(points) - 1)
        if closed:
            radial = [
                point.X - curve_center[0],
                point.Y - curve_center[1],
                point.Z - curve_center[2],
            ]
            radial = subtract(radial, scale(tangent, dot(radial, tangent)))
            growth_directions.append(
                unit(radial) if dot(radial, radial) > 1e-12 else normal
            )
        else:
            growth_directions.append(normal)

    ring_edges = len(ring) if closed else len(ring) - 1
    for i in range(ring_edges):
        add_spring(
            ring[i],
            ring[(i + 1) % len(ring)] if closed else ring[i + 1],
            stitch_width,
            1.0,
        )

    # ------------------------------------------------------------------
    # Relaxation: springs keep stitch sizes, collisions keep stitches apart.
    # ------------------------------------------------------------------
    collision_distance = 0.9 * stitch_width

    def relax(steps):
        for _ in range(steps):
            # springs
            for i, j, rest, stiffness in springs:
                a = points[i]
                b = points[j]
                dx = b[0] - a[0]
                dy = b[1] - a[1]
                dz = b[2] - a[2]
                length = math.sqrt(dx * dx + dy * dy + dz * dz)
                if length < 1e-9:
                    continue
                move = stiffness * (length - rest) / length
                if fixed[i] and fixed[j]:
                    continue
                if fixed[i]:
                    b[0] -= dx * move
                    b[1] -= dy * move
                    b[2] -= dz * move
                elif fixed[j]:
                    a[0] += dx * move
                    a[1] += dy * move
                    a[2] += dz * move
                else:
                    move *= 0.5
                    a[0] += dx * move
                    a[1] += dy * move
                    a[2] += dz * move
                    b[0] -= dx * move
                    b[1] -= dy * move
                    b[2] -= dz * move

            # collisions: sort stitches into a grid, compare only neighbours
            cell = collision_distance
            grid = {}
            for index, p in enumerate(points):
                key = (int(math.floor(p[0] / cell)),
                       int(math.floor(p[1] / cell)),
                       int(math.floor(p[2] / cell)))
                grid.setdefault(key, []).append(index)

            for (cx, cy, cz), members in grid.items():
                for ox in (-1, 0, 1):
                    for oy in (-1, 0, 1):
                        for oz in (-1, 0, 1):
                            others = grid.get((cx + ox, cy + oy, cz + oz))
                            if not others:
                                continue
                            for i in members:
                                for j in others:
                                    if j <= i:
                                        continue
                                    if fixed[i] and fixed[j]:
                                        continue
                                    if (i, j) in linked:
                                        continue
                                    a = points[i]
                                    b = points[j]
                                    dx = b[0] - a[0]
                                    dy = b[1] - a[1]
                                    dz = b[2] - a[2]
                                    d2 = dx * dx + dy * dy + dz * dz
                                    if d2 >= cell * cell or d2 < 1e-12:
                                        continue
                                    dist = math.sqrt(d2)
                                    push = (cell - dist) / dist
                                    if fixed[i]:
                                        b[0] += dx * push
                                        b[1] += dy * push
                                        b[2] += dz * push
                                    elif fixed[j]:
                                        a[0] -= dx * push
                                        a[1] -= dy * push
                                        a[2] -= dz * push
                                    else:
                                        push *= 0.5
                                        a[0] -= dx * push
                                        a[1] -= dy * push
                                        a[2] -= dz * push
                                        b[0] += dx * push
                                        b[1] += dy * push
                                        b[2] += dz * push

    # ------------------------------------------------------------------
    # Work the rounds. The input curve is already the second ring, so every
    # generated round applies the increase immediately.
    # ------------------------------------------------------------------
    grow_from = {}  # stitch index -> index of the stitch it was worked into

    base_stitch_width = stitch_width
    base_stitch_height = stitch_height
    current_stitch_width = base_stitch_width
    current_stitch_height = base_stitch_height

    for round_index in range(rounds):
        per_stitch = increase
        if len(ring) * per_stitch > max_stitches:
            break  # next round would be too big, stop at the last one that fits
        new_ring = []
        children_of = []

        for parent_index, parent in enumerate(ring):
            p = points[parent]

            # Growth follows the local frame of the input curve.
            direction = growth_directions[parent]

            children = []
            for child_index in range(per_stitch):
                jitter = 0.3 * current_stitch_width
                if closed:
                    phase = 2.0 * math.pi * (
                        parent_index + child_index / per_stitch
                    ) / len(ring)
                    offset = [
                        jitter * math.sin(phase),
                        jitter * math.sin(phase + 2.0 * math.pi / 3.0),
                        jitter * math.sin(phase + 4.0 * math.pi / 3.0),
                    ]
                else:
                    offset = [
                        rng.uniform(-jitter, jitter)
                        for _ in range(3)
                    ]
                points.append([
                    p[0] + direction[0] * current_stitch_height + offset[0],
                    p[1] + direction[1] * current_stitch_height + offset[1],
                    p[2] + direction[2] * current_stitch_height + offset[2],
                ])
                fixed.append(False)
                growth_directions.append(direction)
                child = len(points) - 1
                children.append(child)
                new_ring.append(child)
                # the post of the stitch
                add_spring(parent, child, current_stitch_height, 1.0)
            children_of.append(children)

        count = len(new_ring)
        edge_count = count if closed else count - 1
        for k in range(edge_count):
            # top of the round: every stitch is one stitch_width wide
            add_spring(
                new_ring[k],
                new_ring[(k + 1) % count] if closed else new_ring[k + 1],
                current_stitch_width,
                1.0,
            )
            # weak spring to the stitch after next, keeps the round smooth
            if closed:
                add_spring(
                    new_ring[k],
                    new_ring[(k + 2) % count],
                    2.0 * current_stitch_width,
                    0.15,
                )
            elif k + 2 < count:
                add_spring(
                    new_ring[k],
                    new_ring[k + 2],
                    2.0 * current_stitch_width,
                    0.15,
                )

        # faces between the old round and the new round
        parents = len(ring)
        parent_edges = parents if closed else parents - 1
        for j in range(parent_edges):
            children = children_of[j]
            next_index = (j + 1) % parents if closed else j + 1
            next_parent = ring[next_index]
            next_child = children_of[next_index][0]
            for k in range(len(children) - 1):
                faces.append((ring[j], children[k], children[k + 1]))
            faces.append((ring[j], children[-1], next_child))
            faces.append((ring[j], next_child, next_parent))

        ring = new_ring
        relax(iterations)
        current_stitch_width *= height_multiplier
        current_stitch_height = 2.0 * current_stitch_width

    # ------------------------------------------------------------------
    # Build the Rhino mesh
    # ------------------------------------------------------------------
    mesh = rg.Mesh()
    for p in points:
        mesh.Vertices.Add(p[0], p[1], p[2])
    for a, b, c in faces:
        mesh.Faces.AddFace(a, b, c)
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    return mesh


# ======================================================================
# Tangent sphere growth (exercise)
#
# Fill in every line marked TODO. A `...` is a blank you replace with
# the right value; a commented-out line is a call you complete and
# uncomment. The module imports fine as it is, but grow_tangent_spheres
# only works once all TODOs are done.
# ======================================================================

# ----------------------------------------------------------------------
# STEP 1 -- Random directions + rotation
# ----------------------------------------------------------------------

def random_unit_vector():
    """Return a random direction on the unit sphere."""
    z = random.uniform(-1.0, 1.0)
    t = random.uniform(0.0, 2.0 * math.pi)
    r = math.sqrt(1.0 - z * z)
    return rg.Vector3d(r * math.cos(t), r * math.sin(t), z)


def rotate_vector(v, axis, angle_rad):
    """Rotate vector v around axis by angle (radians).

    Params:
        v (Rhino.Geometry.Vector3d): Vector to rotate. It is not changed.
        axis (Rhino.Geometry.Vector3d): Rotation axis.
        angle_rad (float): Rotation angle in radians.

    Returns:
        Rhino.Geometry.Vector3d: The rotated copy of v.
    """
    # TODO 1.1 -- copy the input vector and the axis
    vv = rg.Vector3d(...)
    ax = rg.Vector3d(...)

    # TODO 1.2 -- the axis must be unit length (which Vector3d method?)
    # ax.???()

    # TODO 1.3 -- build a Rhino rotation transform around the world origin
    xform = rg.Transform.Rotation(
        ...,                  # angle_rad
        ...,                  # ax
        rg.Point3d.Origin,
    )

    # TODO 1.4 -- apply the transform to the vector (in place)
    # vv.???(xform)

    return vv


def random_deflect(dir_vec, angle_max):
    """Deflect a direction vector by a random small rotation.

    Idea:
      - build a plane perpendicular to the direction,
      - pick a random axis in that plane,
      - rotate by a random angle up to angle_max.

    Params:
        dir_vec (Rhino.Geometry.Vector3d): Direction to deflect.
        angle_max (float): Largest deflection angle in radians.

    Returns:
        Rhino.Geometry.Vector3d: The deflected direction.
    """
    # TODO 1.5 -- copy and unitize the incoming direction
    d = rg.Vector3d(...)
    # d.???()

    # choose a helper vector that is not (nearly) parallel to d
    helper = rg.Vector3d(0, 0, 1)
    if abs(rg.Vector3d.Multiply(d, helper)) > 0.95:
        helper = rg.Vector3d(0, 1, 0)

    # TODO 1.6 -- build a perpendicular frame U, V around d
    U = rg.Vector3d.CrossProduct(..., ...)
    # U.???()
    V = rg.Vector3d.CrossProduct(..., ...)
    # V.???()

    # 1.7 -- pick a random axis in the perpendicular plane
    phi = random.uniform(0.0, 2.0 * math.pi)
    axis = U * math.cos(phi) + V * math.sin(phi)

    # TODO 1.8 -- rotate by a random angle up to angle_max
    ang = random.uniform(0.0, ...)
    return rotate_vector(d, axis, ang)


# ----------------------------------------------------------------------
# STEP 2 -- Spatial hash (fast collision checks)
# ----------------------------------------------------------------------

def cell_key(pt, cs):
    """Map a 3D point to a grid cell index (ix, iy, iz) for cell size cs."""
    return (
        int(math.floor(pt.X / cs)),
        int(math.floor(pt.Y / cs)),
        int(math.floor(pt.Z / cs)),
    )


def neighbor_keys(k):
    """Yield the 27 cell keys around and including cell k (3x3x3)."""
    x, y, z = k
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                yield (x + dx, y + dy, z + dz)


def can_place_tangent(center, r_child, grid, cs, eps=1e-6):
    """Check whether a sphere can be placed without overlapping others.

    Touching is allowed, overlapping is not. Two spheres overlap when
        distance < r_child + r_existing - eps

    Params:
        center (Rhino.Geometry.Point3d): Center of the new sphere.
        r_child (float): Radius of the new sphere.
        grid (dict): Spatial hash, cell key -> list of (center, radius).
        cs (float): Cell size of the grid.
        eps (float): Tolerance so touching spheres count as free. Default 1e-6.

    Returns:
        bool: True if the sphere fits.
    """
    k = cell_key(center, cs)

    # 2.2 -- only check spheres in nearby grid cells
    for nk in neighbor_keys(k):
        if nk not in grid:
            continue

        for (c2, r2) in grid[nk]:
            # TODO 2.1 -- fill in the overlap rule
            if center.DistanceTo(c2) < (... + ... - eps):
                return False

    return True


def add_to_grid(center, radius, grid, cs):
    """Store (center, radius) in its grid cell for fast lookup later."""
    key = cell_key(center, cs)
    # TODO 2.3 -- what do we store for each sphere?
    grid.setdefault(key, []).append((..., ...))


# ----------------------------------------------------------------------
# STEP 3 + 4 -- Growth
# ----------------------------------------------------------------------

def grow_tangent_spheres(
    seed_pt=None,
    seed_radius=5.0,
    iterations=30,
    radius_decay=0.92,
    branch_chance=0.2,
    angle_max=0.8,
    min_radius=0.5,
    seed_dir=None,
    seed=None,
):
    """Grow a branching chain of touching spheres from a seed sphere.

    Every generation, each tip places one child sphere (sometimes two) that
    touches its parent. The child is a bit smaller and points in a slightly
    deflected direction. Children that would overlap an existing sphere are
    retried in another direction; growth stops when nothing fits anymore.

    Params:
        seed_pt (Rhino.Geometry.Point3d): Start point. Default world origin.
        seed_radius (float): Radius of the first sphere. Default 5.0.
        iterations (int): Maximum number of generations. Default 30.
        radius_decay (float): Shrink factor per generation. Default 0.92.
        branch_chance (float): Chance (0-1) that a tip gets a second child.
            Default 0.2.
        angle_max (float): Largest deflection per generation, in radians.
            Default 0.8. Below about 0.6 a second child never fits beside
            its sibling, so the growth does not branch.
        min_radius (float): Stop growing a branch when spheres get smaller
            than this. Default 0.5.
        seed_dir (Rhino.Geometry.Vector3d): Initial direction. None picks a
            random one. Default None.
        seed (int): Random seed; the same seed gives the same result.
            None gives a new result every time. Default None.

    Returns:
        tuple: (spheres, lines, tip_points)
            spheres    -- list of Rhino.Geometry.Sphere
            lines      -- list of Rhino.Geometry.Line, parent to child
            tip_points -- list of Rhino.Geometry.Point3d, the last tips
    """
    if seed_pt is None:
        seed_pt = rg.Point3d(0, 0, 0)
    if seed is not None:
        random.seed(seed)

    # STEP 3 -- initial direction: use seed_dir if given, otherwise random
    if seed_dir:
        # TODO 3.1 -- copy and unitize seed_dir
        d0 = rg.Vector3d(...)
        # d0.???()
    else:
        d0 = random_unit_vector()

    spheres, lines = [], []

    # TODO 4.1 -- choose the cell size for the spatial hash
    cell_size = max(... * seed_radius, ... * min_radius)

    grid = {}

    # 4.2 -- create the seed sphere and store it in the grid
    spheres.append(rg.Sphere(seed_pt, seed_radius))
    add_to_grid(seed_pt, seed_radius, grid, cell_size)

    # 4.3 -- tips are the active growth states: (point, direction, radius)
    tips = [(seed_pt, d0, seed_radius)]

    for i in range(iterations):

        new_tips = []

        # 4.4 -- grow from each active tip
        for (pt, d, r_parent) in tips:

            # child radius shrinks
            r_child = r_parent * radius_decay
            if r_child < min_radius:
                continue

            # TODO 4.5 -- branching: usually 1 child, sometimes 2
            n_children = 1 + (1 if random.random() < ... else 0)

            for c in range(n_children):

                # TODO 4.6 -- how many attempts to find a free placement?
                for t in range(...):

                    # new direction = deflected parent direction
                    d_child = random_deflect(d, angle_max)
                    d_child.Unitize()

                    # TODO 4.7 -- tangency rule:
                    # distance between centers = r_parent + r_child
                    step = ... + ...
                    new_pt = pt + d_child * step

                    # 4.8 -- accept only if nothing overlaps
                    if can_place_tangent(new_pt, r_child, grid, cell_size, eps=1e-4):

                        spheres.append(rg.Sphere(new_pt, r_child))
                        add_to_grid(new_pt, r_child, grid, cell_size)

                        # connection line from parent to child
                        lines.append(rg.Line(pt, new_pt))

                        # the child becomes a new tip
                        new_tips.append((new_pt, d_child, r_child))
                        break  # placed, stop trying

        # 4.9 -- stop early if nothing new could be placed
        if not new_tips:
            break

        tips = new_tips

    # STEP 5 -- output only the tip points
    tip_points = [pt for (pt, d, r) in tips]

    return spheres, lines, tip_points


# ======================================================================
# Archimedean 3D triangle tile pattern
# ======================================================================

DEFAULT_TRIANGLE_TILE_SIDE_LENGTH = 10.0
DEFAULT_TRIANGLE_TILE_COUNT = 1
DEFAULT_TRIANGLE_TILE_GAP_PERCENT = 0.0
DEFAULT_TRIANGLE_TILE_CONTRAST = 5


def create_archimedean_triangle_tiles(
    tile_color=None,
    contrast=DEFAULT_TRIANGLE_TILE_CONTRAST,
    side_length=DEFAULT_TRIANGLE_TILE_SIDE_LENGTH,
    tile_count=DEFAULT_TRIANGLE_TILE_COUNT,
    gap_percent=DEFAULT_TRIANGLE_TILE_GAP_PERCENT,
    upright_pattern=None,
    inverted_pattern=None,
):
    """Create a triangular Archimedean tile pattern as grouped meshes.

    Each returned mesh represents one tile and contains exactly three
    triangular faces. The three faces share no gaps; gaps are applied only
    between neighboring tiles.

    Params:
        tile_color: RGB color/list/string or None for grayscale. Examples:
            (128, 128, 128), [255, 128, 64], or "255,128,64".
        contrast (int): 0-10. Default 5.
        side_length (float): Length of one tile side. Default 10.0.
        tile_count (int): Number of tiles, starting at the origin. Default 1.
        gap_percent (float): 0-100 mapping to 0-27 percent of the tile side.
            Default 0.0.
        upright_pattern (list[int]): Three values 0-2 for an upright tile.
            0 is dark, 1 is base, 2 is bright.
        inverted_pattern (list[int]): Same values for an inverted tile.

    Returns:
        tuple: (tile_meshes, example_meshes)
            tile_meshes   -- list of one 3-face mesh per pattern tile
            example_meshes -- two adjacent upright/inverted example meshes
    """

    def parse_color(value):
        if value is None:
            return (128, 128, 128)

        if isinstance(value, str):
            parts = [part.strip() for part in value.split(",")]
            if len(parts) == 3:
                return tuple(max(0, min(255, int(float(part))))
                             for part in parts)

        if hasattr(value, "R") and hasattr(value, "G") and hasattr(value, "B"):
            return (int(value.R), int(value.G), int(value.B))

        try:
            values = list(value)
            if len(values) == 3:
                return tuple(max(0, min(255, int(float(v))))
                             for v in values)
        except (TypeError, ValueError):
            pass

        raise ValueError("tile_color must be RGB values or 'r,g,b'")

    def parse_pattern(value, name):
        if value is None:
            result = [1, 1, 1]
        else:
            try:
                if hasattr(value, "Value"):
                    value = value.Value

                if isinstance(value, str):
                    value = value.strip()
                    value = value.strip("[](){}")
                    value = value.replace(";", ",")
                    value = value.replace(" ", ",")
                    raw_values = [part for part in value.split(",") if part.strip()]
                elif isinstance(value, (list, tuple)):
                    if len(value) == 1 and isinstance(value[0], (list, tuple)):
                        value = value[0]
                    raw_values = list(value)
                else:
                    raw_values = list(value)

                result = []
                for item in raw_values:
                    if hasattr(item, "Value"):
                        item = item.Value
                    numeric = float(item)
                    if not math.isfinite(numeric) or numeric != int(numeric):
                        raise ValueError
                    result.append(int(numeric))
            except (TypeError, ValueError, OverflowError):
                raise ValueError(name + " must contain three integers from 0 to 2")

        if len(result) != 3:
            raise ValueError(name + " must contain exactly three values")
        if any(v < 0 or v > 2 for v in result):
            raise ValueError(name + " values must be between 0 and 2")
        return result

    def scalar_value(value, default=None):
        if value is None:
            return default
        if hasattr(value, "Value"):
            try:
                value = value.Value
            except Exception:
                pass
        if isinstance(value, (list, tuple)):
            if len(value) == 0:
                return default
            value = value[0]
        return value

    contrast = scalar_value(contrast, DEFAULT_TRIANGLE_TILE_CONTRAST)
    try:
        contrast = float(contrast)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("contrast must be a number between 0 and 10")
    if not math.isfinite(contrast):
        raise ValueError("contrast must be a number between 0 and 10")
    contrast = max(0.0, min(10.0, contrast))

    side_length = scalar_value(side_length, DEFAULT_TRIANGLE_TILE_SIDE_LENGTH)
    try:
        side_length = float(side_length)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("side_length must be a positive number")
    if not math.isfinite(side_length) or side_length <= 0:
        raise ValueError("side_length must be a positive number")

    tile_count = scalar_value(tile_count, DEFAULT_TRIANGLE_TILE_COUNT)
    try:
        tile_count_float = float(tile_count)
        tile_count = int(tile_count_float)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("tile_count must be a positive integer")
    if tile_count < 1 or tile_count_float != tile_count:
        raise ValueError("tile_count must be a positive integer")
    if tile_count > 10000:
        raise ValueError("tile_count is limited to 10000 for Rhino/Grasshopper performance")

    gap_percent = scalar_value(gap_percent, DEFAULT_TRIANGLE_TILE_GAP_PERCENT)
    try:
        gap_percent = float(gap_percent)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("gap_percent must be a number between 0 and 100")
    if not math.isfinite(gap_percent):
        raise ValueError("gap_percent must be a number between 0 and 100")
    gap_percent = max(0.0, min(100.0, gap_percent))
    mapped_gap_percent = gap_percent * 0.27

    base = parse_color(tile_color)
    upright_pattern = parse_pattern(upright_pattern, "upright_pattern")
    inverted_pattern = parse_pattern(inverted_pattern, "inverted_pattern")

    contrast_fraction = contrast / 10.0

    def shade(component):
        dark = component * (1.0 - contrast_fraction)
        bright = component + (255.0 - component) * contrast_fraction
        return (
            int(round(dark)),
            int(round(component)),
            int(round(bright)),
        )

    shades = (
        tuple(shade(channel)[0] for channel in base),
        tuple(shade(channel)[1] for channel in base),
        tuple(shade(channel)[2] for channel in base),
    )

    face_colors = tuple(
        sd.Color.FromArgb(rgb[0], rgb[1], rgb[2])
        for rgb in shades
    )

    height = side_length * math.sqrt(3.0) * 0.5
    e1 = rg.Vector3d(side_length, 0.0, 0.0)
    e2 = rg.Vector3d(side_length * 0.5, height, 0.0)

    def lattice_point(i, j):
        return rg.Point3d(
            i * e1.X + j * e2.X,
            i * e1.Y + j * e2.Y,
            0.0,
        )

    def triangle_vertices(i, j, upright):
        p0 = lattice_point(i, j)
        p1 = lattice_point(i + 1, j)
        p2 = lattice_point(i, j + 1)
        if upright:
            return (p0, p1, p2)
        p3 = lattice_point(i + 1, j + 1)
        return (p1, p2, p3)

    def triangle_center(vertices):
        return rg.Point3d(
            (vertices[0].X + vertices[1].X + vertices[2].X) / 3.0,
            (vertices[0].Y + vertices[1].Y + vertices[2].Y) / 3.0,
            0.0,
        )

    # One physical clearance is used for both kinds of gap.
    target_gap_distance = side_length * mapped_gap_percent / 100.0
    polygon_inset = target_gap_distance * 0.5

    def offset_triangle(vertices, distance, edge_distances=None):
        center = triangle_center(vertices)
        shifted_edges = []

        for edge_index in range(3):
            edge_distance = (
                edge_distances[edge_index]
                if edge_distances is not None
                else distance
            )
            p = vertices[edge_index]
            q = vertices[(edge_index + 1) % 3]

            edge_x = q.X - p.X
            edge_y = q.Y - p.Y
            edge_length = math.sqrt(edge_x * edge_x + edge_y * edge_y)
            if edge_length <= 1e-12:
                return vertices

            left_normal = rg.Vector3d(-edge_y / edge_length,
                                      edge_x / edge_length,
                                      0.0)
            right_normal = rg.Vector3d(edge_y / edge_length,
                                       -edge_x / edge_length,
                                       0.0)

            midpoint = rg.Point3d(
                (p.X + q.X) * 0.5,
                (p.Y + q.Y) * 0.5,
                0.0,
            )

            to_center_x = center.X - midpoint.X
            to_center_y = center.Y - midpoint.Y
            if left_normal.X * to_center_x + left_normal.Y * to_center_y > 0:
                inward_normal = left_normal
            else:
                inward_normal = right_normal

            shifted_edges.append((
                rg.Point3d(midpoint.X + inward_normal.X * edge_distance,
                           midpoint.Y + inward_normal.Y * edge_distance,
                           0.0),
                rg.Vector3d(edge_x, edge_y, 0.0),
            ))

        inset_vertices = []
        for vertex_index in range(3):
            previous_edge = shifted_edges[(vertex_index - 1) % 3]
            next_edge = shifted_edges[vertex_index]

            p1 = previous_edge[0]
            v1 = previous_edge[1]
            p2 = next_edge[0]
            v2 = next_edge[1]

            cross = v1.X * v2.Y - v1.Y * v2.X
            if abs(cross) <= 1e-12:
                inset_vertices.append(vertices[vertex_index])
                continue

            delta_x = p2.X - p1.X
            delta_y = p2.Y - p1.Y
            t = (delta_x * v2.Y - delta_y * v2.X) / cross
            inset_vertices.append(rg.Point3d(
                p1.X + v1.X * t,
                p1.Y + v1.Y * t,
                0.0,
            ))

        return tuple(inset_vertices)

    def make_tile(i, j, upright):
        vertices = offset_triangle(
            triangle_vertices(i, j, upright),
            polygon_inset,
        )
        center = triangle_center(vertices)

        mesh = rg.Mesh()

        sector_vertices = (
            (center, vertices[1], vertices[2]),
            (center, vertices[0], vertices[1]),
            (center, vertices[2], vertices[0]),
        )

        if upright:
            pattern = upright_pattern
        else:
            pattern = inverted_pattern

            # Pattern 7 is interpreted in the upright frame, then rotated 180°.
            sector_vertices = (
                (center, vertices[0], vertices[1]),
                (center, vertices[1], vertices[2]),
                (center, vertices[2], vertices[0]),
            )

        for sector_index in range(3):
            sector = sector_vertices[sector_index]
            face_points = offset_triangle(
                sector,
                polygon_inset,
                edge_distances=(polygon_inset, 0.0, polygon_inset),
            )

            base_index = mesh.Vertices.Count
            shade_index = pattern[sector_index]
            face_color = face_colors[shade_index]
            for point in face_points:
                mesh.Vertices.Add(point)
                mesh.VertexColors.Add(face_color)
            mesh.Faces.AddFace(base_index, base_index + 1, base_index + 2)

        mesh.Normals.ComputeNormals()
        mesh.Compact()
        return mesh

    start = (0, 0, True)
    queue = [start]
    depths = {start: 0}
    centers = {start: triangle_center(triangle_vertices(0, 0, True))}

    def neighbors(cell):
        i, j, upright = cell
        if upright:
            return (
                (i, j, False),
                (i - 1, j, False),
                (i, j - 1, False),
            )
        return (
            (i, j, True),
            (i + 1, j, True),
            (i, j + 1, True),
        )

    start_index = 0
    while start_index < len(queue) and len(queue) < tile_count:
        cell = queue[start_index]
        start_index += 1
        i, j, upright = cell
        raw_vertices = triangle_vertices(i, j, upright)
        centers[cell] = triangle_center(raw_vertices)

        for neighbor in neighbors(cell):
            if len(queue) >= tile_count:
                break
            if neighbor not in depths:
                depths[neighbor] = depths[cell] + 1
                ni, nj, nupright = neighbor
                centers[neighbor] = triangle_center(
                    triangle_vertices(ni, nj, nupright)
                )
                queue.append(neighbor)

    ordered = sorted(
        queue,
        key=lambda cell: (
            depths[cell],
            -math.atan2(
                centers[cell].Y - centers[start].Y,
                centers[cell].X - centers[start].X,
            ),
        ),
    )

    tile_meshes = []
    for cell in ordered[:tile_count]:
        tile_meshes.append(make_tile(cell[0], cell[1], cell[2]))

    example_meshes = [
        make_tile(0, 0, True),
        make_tile(0, 0, False),
    ]

    return tile_meshes, example_meshes
