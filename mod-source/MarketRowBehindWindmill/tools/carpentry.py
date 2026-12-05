"""Fixed shed jetty, roof ramp, enclosed foundations and a two-pillar lookout."""
import itertools
import math


LINER_EDGE_INSET = .012
LINER_THICKNESS_SCALE = .25
LINER_FACE_GAP = .005


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


class Carpenter:
    def __init__(self, place, stone, reverse, shed, profile, api):
        self.place, self.stone, self.reverse, self.shed = place, stone, reverse, shed
        self.profile, self.api, self.indices = profile, api, {}
        self.lo = [stone['collision_bounds']['Min'][k] for k in 'XYZ']
        self.hi = [stone['collision_bounds']['Max'][k] for k in 'XYZ']
        self.w, self.d = self.hi[0] - self.lo[0], self.hi[2] - self.lo[2]

    def emit(self, asset, role, pos, rot, scale, **extra):
        index = self.indices.get(role, 0)
        self.indices[role] = index + 1
        return self.place(asset, role, index, pos, rot, scale, **extra)

    def tile(self, role, xs, zs, y, *, physical=True):
        asset = self.stone if physical else self.reverse
        return self.emit(asset, role, [xs[1], y, zs[0]], [0., 0., 0.],
                         [(xs[1] - xs[0]) / self.w, 1., (zs[1] - zs[0]) / self.d],
                         x_span=xs, z_span=zs, surface_y=y)

    def deck(self, role, xs, zs, y, *, physical=True):
        output = []
        nx, nz = math.ceil((xs[1] - xs[0]) / self.w), math.ceil((zs[1] - zs[0]) / self.d)
        for i in range(nx):
            xx = [xs[0] + (xs[1] - xs[0]) * j / nx for j in (i, i + 1)]
            for k in range(nz):
                zz = [zs[0] + (zs[1] - zs[0]) * j / nz for j in (k, k + 1)]
                tile = self.tile(role, xx, zz, y, physical=physical)
                self.underside(role + 'Underside', tile['position'], tile['scale'])
                output.append(tile['hash'])
        return output

    def underside(self, role, pos, scale):
        (inset_x, inset_z), liner_scale = self.liner_fit(scale)
        self.emit(self.reverse, role, [pos[0] - inset_x, pos[1] + self.lo[1] - LINER_FACE_GAP,
                                      pos[2] + self.d * scale[2] - inset_z],
                  [math.pi, 0., 0.], liner_scale, top_y=pos[1])

    def liner_fit(self, scale):
        # The render-only plate still has modeled edges. Recess those edges
        # from the main slab so their parallel faces cannot fight at the seam.
        inset_x = min(LINER_EDGE_INSET, self.w * scale[0] / 4)
        inset_z = min(LINER_EDGE_INSET, self.d * scale[2] / 4)
        return (inset_x, inset_z), [scale[0] - 2 * inset_x / self.w, scale[1] * LINER_THICKNESS_SCALE,
                                    scale[2] - 2 * inset_z / self.d]

    def panel(self, role, a, b, normal, ground, *, physical=True):
        length = math.dist(a, b)
        u = [(b[i] - a[i]) / length for i in range(3)]
        v = cross(u, normal)
        origin = b
        if v[1] < 0:
            u, v, origin = [-x for x in u], [-x for x in v], a
        height = (max(a[1], b[1]) - ground) / v[1]
        if height < 1e-6:
            return
        matrix = [[u[i], normal[i], v[i]] for i in range(3)]
        pos = [origin[i] - v[i] * height for i in range(3)]
        scale = [length / self.w, 1., height / self.d]
        asset = self.stone if physical else self.reverse
        outer = self.emit(asset, role, pos, self.api.matrix_euler(matrix), scale,
                          top_edge=[a, b], outward_normal=normal, ground_y=ground)
        if role in {'StairSide', 'HouseRampSide', 'ApproachBridgeWall', 'EndingWall'}:
            inner = [[-u[i], -normal[i], v[i]] for i in range(3)]
            (inset_x, inset_z), liner_scale = self.liner_fit(scale)
            inner_pos = [pos[i] - u[i] * (length - inset_x) + v[i] * inset_z
                         + normal[i] * (self.lo[1] - LINER_FACE_GAP) for i in range(3)]
            self.emit(self.reverse, role + 'Inner', inner_pos, self.api.matrix_euler(inner), liner_scale,
                      back_of=outer['hash'], outward_normal=[-n for n in normal])

    def wall(self, role, a, b, normal, ground, *, physical=True):
        count = max(1, math.ceil(math.hypot(b[0] - a[0], b[2] - a[2]) / self.w))
        assert abs(a[1] - b[1]) < 1e-6
        for i in range(count):
            s = [a[j] + (b[j] - a[j]) * i / count for j in range(3)]
            e = [a[j] + (b[j] - a[j]) * (i + 1) / count for j in range(3)]
            cursor = ground
            while cursor < s[1] - 1e-6:
                top = min(s[1], cursor + self.d)
                self.panel(role, [s[0], top, s[2]], [e[0], top, e[2]], normal, cursor, physical=physical)
                cursor = top

    def enclosure(self, role, xs, zs, ground, top, *, physical=True):
        depth = self.hi[1] - self.lo[1]
        for z, normal in [(zs[0], [0., 0., -1.]), (zs[1], [0., 0., 1.])]:
            self.wall(role, [xs[0], top, z], [xs[1], top, z], normal, ground, physical=physical)
        for x, normal in [(xs[0], [-1., 0., 0.]), (xs[1], [1., 0., 0.])]:
            self.wall(role, [x, top, zs[0] + depth], [x, top, zs[1] - depth], normal, ground, physical=physical)

    def pillar(self, role, center, width, ground, top):
        start = self.indices.get(role, 0)
        xs, zs = [[p - width / 2, p + width / 2] for p in center]
        # Butt the short faces against the long faces; four full-width panels
        # would overlap at every corner. Local -Y is the slab's inward depth.
        self.enclosure(role, xs, zs, ground, top)
        return {'center_xz': center, 'width': width, 'ground_y': ground, 'top_y': top,
                'faces': self.indices[role] - start, 'corner_joint': 'Butt joint; short faces trimmed by slab thickness'}

    def bridge_connection(self, bridge, start, end, rail_width, left_extension, ground):
        length = math.dist(start, end)
        tangent = [(end[i] - start[i]) / length for i in range(3)]
        horizontal = math.hypot(tangent[0], tangent[2])
        side = [-tangent[2] / horizontal, 0., tangent[0] / horizontal]
        down = [-v for v in cross(side, tangent)]
        local_z = cross(tangent, down)
        matrix = [[tangent[i], down[i], local_z[i]] for i in range(3)]
        lo, hi = bridge['collision_bounds']['Min'], bridge['collision_bounds']['Max']
        width = rail_width + left_extension
        scale = [length / (hi['X'] - lo['X']), 1., width / (hi['Z'] - lo['Z'])]
        # From the house landing toward the lift, +side is left. Keep the
        # far deck edge fixed and add width toward the gap beside that rail.
        center = [(a + b + s * left_extension) / 2 for a, b, s in zip(start, end, side)]
        local_center = [(lo['X'] + hi['X']) / 2, lo['Y'], (lo['Z'] + hi['Z']) / 2]
        pos = [center[i] - sum(matrix[i][j] * local_center[j] * scale[j] for j in range(3)) for i in range(3)]
        tile = self.emit(bridge, 'ApproachBridge', pos, self.api.matrix_euler(matrix), scale,
                         start=start, end=end, width=width, left_extension=left_extension,
                         surface_basis='Inverted native bridge lower-Y deck face')
        for sign in (-1, 1):
            normal = [sign * v for v in side]
            # Keep the established rail alignment at the two landings.
            offset = rail_width / 2 + self.hi[1] - self.lo[1] + .01
            for i in range(6):
                ends = [[start[j] + (end[j] - start[j]) * f / 6 + normal[j] * offset for j in range(3)] for f in (i, i + 1)]
                top = max(p[1] for p in ends) + .25
                for point in ends:
                    point[1] = top
                self.wall('ApproachBridgeWall', *ends, normal, ground)
        return tile

    def descending_roof(self, role, xs, zs, west_y, sy):
        bounds = self.shed['collision_bounds']
        z0, y0 = self.profile['back']
        z1, y1 = self.profile['front']
        sx, sz = (zs[1] - zs[0]) / (bounds['Max']['X'] - bounds['Min']['X']), (xs[1] - xs[0]) / (z1 - z0)
        drop = sy * (y1 - y0)
        pos = [xs[0] + sz * z1, west_y - sy * y1, zs[0] - bounds['Min']['X'] * sx]
        return self.emit(self.shed, role, pos, [0., -math.pi / 2, 0.], [sx, sy, sz],
                         x_span=xs, z_span=zs, surface_y=west_y, exit_y=west_y - drop,
                         roof_profile=self.profile, additional_pitch_degrees=0.)

    def house_corner(self, config, foot, foot_zs, ground):
        landing_y = foot[1] - .4
        xs = [foot[0] - 1.6 - config['extra_depth'], foot[0] - .8]
        zs = [foot_zs[0], foot_zs[1] + config['front_extension']]
        corner = self.tile('GrassEntryStep', xs, zs, landing_y)
        self.underside('HouseCornerUnderside', corner['position'], corner['scale'])
        self.tile('GrassEntryStep', [xs[1], foot[0]], foot_zs, foot[1] - .2)

        slab_depth = self.hi[1] - self.lo[1]
        wall_top = landing_y - slab_depth
        for z, normal in [(zs[0], [0., 0., -1.]), (zs[1], [0., 0., 1.])]:
            self.wall('HouseCornerWall', [xs[0], wall_top, z], [xs[1], wall_top, z], normal, ground)
        self.wall('HouseCornerWall', [xs[0], wall_top, zs[0] + slab_depth],
                  [xs[0], wall_top, zs[1] - slab_depth], [-1., 0., 0.], ground)
        # Close the exposed return beside the unchanged, narrower upper pad.
        self.wall('HouseCornerWall', [xs[1], wall_top, foot_zs[1]],
                  [xs[1], wall_top, zs[1] - slab_depth], [1., 0., 0.], ground)

        # Fit a walkable slab along the open west side, up to the corner deck.
        # Local X runs uphill and the complete high edge meets the landing.
        run = config['slope_run']
        rise = landing_y - config['slope_foot_y']
        if not 0 < rise < run:
            raise ValueError('House corner slope needs a positive rise smaller than its run')
        slope_zs = [zs[0] + .4, zs[0] + .4 + config['slope_width']]
        start = [xs[0] - run, config['slope_foot_y'], slope_zs[0]]
        end = [xs[0], landing_y, slope_zs[0]]
        angle = math.atan2(rise, run)
        slope = self.emit(self.stone, 'HouseCornerSlope', end, [0., 0., angle],
                          [math.hypot(run, rise) / self.w, 1., config['slope_width'] / self.d],
                          start=start, end=end, z_span=slope_zs)
        # Each bay has a vertical edge. Recess it behind the angled slab's
        # side so the top of the bay can tuck up under the walking surface.
        wall_inset = .025
        side_zs = [slope_zs[0] + wall_inset, slope_zs[1] - wall_inset]
        bays = math.ceil(run / .25)
        for z, normal in [(side_zs[0], [0., 0., -1.]), (side_zs[1], [0., 0., 1.])]:
            for i in range(bays):
                x0, x1 = [start[0] + run * j / bays for j in (i, i + 1)]
                top = start[1] + rise * i / bays - wall_inset
                self.wall('HouseCornerSlopeWall', [x0, top, z], [x1, top, z], normal, ground)
        end_face_x = start[0] + slab_depth * math.sin(angle) + .008
        end_face_top = start[1] + (end_face_x - start[0]) * rise / run - wall_inset
        self.panel('HouseCornerSlopeEnd', [end_face_x, end_face_top, side_zs[0] + slab_depth],
                   [end_face_x, end_face_top, side_zs[1] - slab_depth], [-1., 0., 0.], ground)
        return {'hash': corner['hash'], 'x_span': xs, 'z_span': zs, 'surface_y': landing_y,
                'slope_hash': slope['hash'], 'slope_start': start, 'slope_end': end, 'slope_z_span': slope_zs}

    def hoist_caps(self, lift):
        bounds = lift['model_bounds']
        tip_y = lift['fixed_vertical_track'][1][1] + bounds['max']['Y']
        cap_y = tip_y - self.lo[1] + .005
        low_y = cap_y - lift['travel']
        cap_xs = [lift['upper_floor'][0] + bounds[k]['X'] + s for k, s in [('min', -.2), ('max', .2)]]
        cap_zs = [lift['upper_floor'][2] + bounds[k]['Z'] + s for k, s in [('min', -.2), ('max', .2)]]
        upper = self.deck('ElevatorHoistCap', cap_xs, cap_zs, cap_y)
        # The chain assembly passes through the lower cap when the lift rises.
        lower = self.deck('ElevatorHoistLowerCap', cap_xs, cap_zs, low_y, physical=False)
        wall_xs = [cap_xs[0] + .015, cap_xs[1] - .015]
        wall_zs = [cap_zs[0] + .015, cap_zs[1] - .015]
        wall_base, wall_top = low_y + .008, tip_y - .005
        self.enclosure('ElevatorHoistWall', wall_xs, wall_zs, wall_base, wall_top, physical=False)
        return {'x_span': cap_xs, 'z_span': cap_zs, 'top_y': cap_y, 'lower_top_y': low_y,
                'chain_tip_y_at_upper_stop': tip_y, 'chain_tip_y_at_lower_stop': tip_y - lift['travel'],
                'hashes': upper, 'lower_hashes': lower, 'wall_base_y': wall_base, 'wall_top_y': wall_top}

    def approach(self, config, lift, stairs, bridge):
        left, y, z = lift['boarding_east_x'], lift['upper_floor'][1], lift['upper_floor'][2]
        width, run = config['width'], config['roof_run']
        zs = [z - width / 2, z + width / 2]
        first = self.descending_roof('JettyShed', [left, left + run], zs, y, config['vertical_scale'])
        second_y = first['exit_y'] - config['step_down']
        second_run = run * config['ending_depth_multiplier']
        second = self.descending_roof('StepDownShed', [left + run, left + run + second_run], zs, second_y, config['vertical_scale'])
        pier_x = left + 1.2
        pier_top = y + (first['exit_y'] - y) * 1.2 / run - .25
        piers = [self.pillar('JettyPier', [pier_x, zz], .7, lift['ground_y'] - .15, pier_top)
                 for zz in [zs[0] + .5, zs[1] - .5]]
        torch_x = left + run - .8
        torch_y = y + (first['exit_y'] - y) * (torch_x - left) / run
        torches = {'North': [torch_x, torch_y, zs[0] + .4], 'South': [torch_x, torch_y, zs[1] - .4]}
        foot = stairs['stair_foot']
        foot_zs = [foot[2] - stairs['stair_width'] / 2, foot[2] + stairs['stair_width'] / 2]
        house_corner = self.house_corner(config['house_corner'], foot, foot_zs, config['wall_ground_y'])
        # Start inside the second roof's north edge; end on the first entry
        # pad. The narrow bridge replaces the grass gap seen in the test.
        start_x = left + 2 * run - 1.
        start_y = second_y - (second_y - second['exit_y']) * (start_x - second['x_span'][0]) / second_run
        start = [start_x, start_y, zs[0] + .2]
        end = [foot[0] - 1.2, foot[1] - .4, foot_zs[1] - .25]
        connector = self.bridge_connection(bridge, start, end, config['bridge_width'],
                                           config['bridge_left_extension_m'], config['wall_ground_y'])
        # Leave the bridge mouth open on the north edge. All walls are level
        # sections, outside the walking footprint, with matching inner faces.
        x0, x1 = second['x_span']
        depth = self.hi[1] - self.lo[1]
        offset = depth + .01
        mouth = [start_x - config['bridge_width'] / 2 - .25, start_x + config['bridge_width'] / 2 + .25]
        for xx in ([x0, mouth[0]], [mouth[1], x1]):
            self.wall('EndingWall', [xx[0], second_y + .25, zs[0] - offset], [xx[1], second_y + .25, zs[0] - offset], [0., 0., -1.], config['wall_ground_y'])
        self.wall('EndingWall', [x0, second_y + .25, zs[1] + offset], [x1, second_y + .25, zs[1] + offset], [0., 0., 1.], config['wall_ground_y'])
        self.wall('EndingWall', [x1 + offset, second['exit_y'] + .25, zs[0] - offset],
                  [x1 + offset, second['exit_y'] + .25, zs[1] + offset], [1., 0., 0.], config['wall_ground_y'])
        corner = self.tile('JettyCornerStep', [start_x - .85, start_x + .85], [zs[0] - .65, zs[0] + .35], start_y + config['corner_step_height'])
        self.underside('JettyCornerStepUnderside', corner['position'], corner['scale'])
        hoist = self.hoist_caps(lift)
        return {'kind': 'Two unpitched shed roofs, step down, slim inverted drawbridge with stone sides, entry pads and existing roof stairs',
                'roof_hashes': [first['hash'], second['hash']], 'first_x_span': first['x_span'], 'second_x_span': second['x_span'],
                'z_span': zs, 'boarding_y': y, 'step_down_m': config['step_down'], 'grass_exit_y': second['exit_y'],
                'grass_waypoints': [[left + 2 * run, second['exit_y'], z], [3., 115.3, 68.], [foot[0] - 1.6, foot[1] - .4, foot[2]]],
                'grass_height_status': 'Native terrain is retained; estimated landing/grass contact needs an in-game check',
                'bridge_hash': connector['hash'], 'bridge_start': start, 'bridge_end': end,
                'ending_depth_multiplier': config['ending_depth_multiplier'], 'corner_step_hash': corner['hash'],
                'house_corner': house_corner, 'wall_ground_y': config['wall_ground_y'], 'hoist_cap': hoist,
                'torch_positions': torches, 'piers': piers}

    def table(self, config, entrance, plaza_y, asset, model):
        dx, dz = config['center_offset_xz']
        center = [entrance[0] + dx, plaza_y + config['height'], entrance[2] + dz]
        scale = [config['scale']] * 3
        rotation = [0., 0., 0.]
        limits = self.api.market_groups.bounds(model, rotation, scale, [0., 0., 0.], self.api)
        lo, hi = limits['min'], limits['max']
        position = [center[0] - (lo[0] + hi[0]) / 2, center[1] - hi[1], center[2] - (lo[2] + hi[2]) / 2]
        xs, zs = [[position[i] + corner[i] for corner in (lo, hi)] for i in (0, 2)]
        table = self.emit(asset, 'Table', position, rotation, scale, x_span=xs, z_span=zs, surface_y=center[1])
        return {'center': center, 'x_span': xs, 'z_span': zs, 'top_y': center[1], 'ground_y': plaza_y,
                'hash': table['hash'], 'actor': table['actor'], 'source_actor': table['source_actor']}

    def finish(self, config, stairs, roof_steps, ladder_landing):
        ground = config['foundation_ground_y']
        xs, zs, top = config['plaza_x_span'], config['plaza_z_span'], config['plaza_y']
        self.enclosure('PlazaFoundation', xs, zs, ground, top - .26)
        self.enclosure('UpperDeckFoundation', stairs['landing_x_span'], stairs['landing_z_span'], ground, stairs['landing_y'] + self.lo[1])
        middle = stairs['intermediate_landing']
        self.enclosure('IntermediateFoundation', middle['x_span'], middle['z_span'], ground, middle['top_y'] + self.lo[1])
        for p in stairs['placements']:
            if p['role'] in ('Landing', 'IntermediateLanding'):
                self.underside('HouseDeckUnderside', p['position'], p['scale'])
        pad_x0, pad_x1 = ladder_landing['x_span']
        pad_z0, pad_z1 = ladder_landing['z_span']
        slab_depth = self.hi[1] - self.lo[1]
        inset = slab_depth + .01
        for p in roof_steps:
            x0, x1 = p['x_span']
            top = p['surface_y'] + config['stair_rail_height']
            for zz, normal in [(p['z_span'][0] - inset, [0., 0., -1.]), (p['z_span'][1] + inset, [0., 0., 1.])]:
                rails = [(x0, x1, top)]
                if normal[2] < 0 and pad_z0 < zz + slab_depth and pad_z1 > zz and pad_x0 < x1 and pad_x1 > x0:
                    a, b = max(x0, pad_x0), min(x1, pad_x1)
                    underside_y = ladder_landing['top_y'] + self.lo[1] - .01
                    rails = [(x0, a, top), (a, b, min(top, underside_y)), (b, x1, top)]
                for a, b, y in rails:
                    if b - a > 1e-6:
                        self.wall('StairSide', [a, y, zz], [b, y, zz], normal, config['stair_wall_ground_y'])

    def house_ramp(self, config, stairs, entrance, plaza_y, transform):
        zs = [entrance[2] + config['start_offset_z'], stairs['landing_z_span'][0]]
        xs = config['x_span']
        rise, run = stairs['landing_y'] - plaza_y, zs[1] - zs[0]
        native_rise = config['vertical_scale'] * (self.profile['front'][1] - self.profile['back'][1])
        pitch = math.degrees(math.atan2(rise, run) - math.asin(native_rise / math.hypot(rise, run)))
        tread = {'x_span': zs, 'z_span': [-xs[1], -xs[0]], 'top_y': stairs['landing_y'],
                 'start_y': plaza_y - .0001, 'pitch_degrees': pitch, 'vertical_scale': config['vertical_scale']}
        (p, r, s), survey = transform(self.shed['collision_bounds'], self.profile, tread)
        tile = self.emit(self.shed, 'HouseRamp', [-p[2], p[1], p[0]], [r[0], 0., 0.], s,
                         x_span=xs, z_span=zs, surface_y=stairs['landing_y'], start_y=plaza_y,
                         run_axis='z', **survey)
        for xx, normal in [(xs[0], [-1., 0., 0.]), (xs[1], [1., 0., 0.])]:
            offset_x = xx + normal[0] * (self.hi[1] - self.lo[1] + .01)
            for i in range(4):
                z0, z1 = [zs[0] + run * j / 4 for j in (i, i + 1)]
                top = plaza_y + rise * (i + 1) / 4 + config['rail_height']
                if normal[0] < 0 and i == 3:
                    # Finish below the ladder landing where the two overlap.
                    top = stairs['landing_y'] + self.lo[1] - .005
                elif normal[0] > 0 and i == 0:
                    # Keep the buried support course and open the alley entry.
                    top = min(config['ground_y'] + self.d, config['alley_floor_y'] + self.lo[1])
                self.wall('HouseRampSide', [offset_x, top, z0], [offset_x, top, z1], normal, config['ground_y'])
        return tile

    def lookout(self, config, parts, stairs, ramp, info):
        flag = next(p for p in parts if p['id'] == 'Flag')
        native = info[flag['source_actor']]
        m = self.api.euler_matrix(flag['rotation_radians'])
        corners = [[flag['position'][i] + sum(m[i][j] * c[j] for j in range(3)) for i in range(3)]
                   for c in itertools.product(*[(native['ModelAabbMin'][k], native['ModelAabbMax'][k]) for k in 'XYZ'])]
        rope_min, rope_max = [[fn(p[i] for p in corners) for i in range(3)] for fn in (min, max)]
        y = math.ceil(rope_max[1] * 10) / 10
        foot, width = stairs['stair_foot'], config['pillar_width']
        pier_x = stairs['landing_x_span'][0] + width / 2
        margin = config['cap_margin']
        xs = [pier_x - width / 2 - margin, pier_x + width / 2 + margin]
        zs = [foot[2] - stairs['stair_width'] / 2 - margin, foot[2] + stairs['stair_width'] / 2 + margin]
        pillars = [self.pillar('RopePillar', [pier_x, zz], width, stairs['landing_y'], y + self.lo[1] - .008)
                   for zz in [foot[2] - stairs['stair_width'] / 2 + width / 2, foot[2] + stairs['stair_width'] / 2 - width / 2]]
        tiles = self.deck('RopePlatform', xs, zs, y)
        # Add a matching two-plate strip on the elevator-facing side.
        extension_xs = [xs[0] - (xs[1] - xs[0]), xs[0]]
        tiles += self.deck('RopePlatform', extension_xs, zs, y)
        # Wrap around the northern pillar corner. A small landing on the
        # terrace receives the ladder; its back rail stays outside the pillar.
        base = [pier_x, stairs['landing_y'], zs[0] - .2]
        west, north = config['ladder_foot_landing_extent_xz']
        shift_x = config['ladder_foot_landing_shift_x']
        landing_xs = [pier_x - west + shift_x, ramp['x_span'][0] + shift_x]
        # The shifted slab overhangs the incline. Back it away from the
        # crest enough to leave clearance below the full stone thickness.
        rise_per_m = ramp['roof_rise'] / (ramp['z_span'][1] - ramp['z_span'][0])
        setback = (self.hi[1] - self.lo[1] + .02) / rise_per_m
        landing_zs = [base[2] - north - setback, stairs['landing_z_span'][0] - setback]
        self.deck('LadderFootLanding', landing_xs, landing_zs, stairs['landing_y'])
        base[1] -= config['ladder_drop']
        ladder_top_y = y + config['ladder_extension'] - config['ladder_drop']
        trim = (ladder_top_y - base[1]) * config['ladder_trim_fraction_per_end']
        base[1] += trim + config['ladder_raise_m']
        return {'platform_x_span': [extension_xs[0], xs[1]], 'platform_z_span': zs, 'platform_y': y, 'platform_hashes': tiles,
                'pillars': pillars, 'rope_model_bounds': {'min': rope_min, 'max': rope_max},
                'ladder_base': base, 'ladder_top': [base[0], ladder_top_y - trim + config['ladder_raise_m'], base[2]],
                'ladder_trim_m_per_end': trim,
                'ladder_rotation': [0., math.pi, 0.],
                'ladder_foot_landing': {'x_span': landing_xs, 'z_span': landing_zs, 'top_y': stairs['landing_y']},
                'attachment_status': 'Pillar locations follow the marked terrace edges; free rope endpoints inferred from screenshots/bounds, so exact attachment needs an in-game check'}

    def lights(self, lookout, approach):
        lights = []
        for index, pillar in enumerate(lookout['pillars']):
            x, z = pillar['center_xz']
            for level, dy in enumerate((1.6, 4.1, 6.6)):
                lights.append({'id': f'Pillar_{index}_{level}', 'position': [x - pillar['width'] / 2 - 1.15, pillar['ground_y'] + dy, z]})
            sign = -1. if index == 0 else 1.
            for level, dy in enumerate((2., 6.5)):
                lights.append({'id': f'PillarCorner_{index}_{level}', 'position': [x, pillar['ground_y'] + dy, z + sign * (pillar['width'] / 2 + 1.15)]})
        lights.append({'id': 'JettyTurn', 'position': [approach['bridge_start'][0], approach['bridge_start'][1] + 1.7, approach['bridge_start'][2] - .5]})
        lights.append({'id': 'JettyEnd', 'position': [approach['second_x_span'][1] + .8, approach['grass_exit_y'] + 1.7, sum(approach['z_span']) / 2]})
        return lights
