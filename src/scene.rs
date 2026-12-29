//! The sky: a day-long path with the sun or moon where it is now.
//! Fenn canvases have flat fills only, so gradients are bands. Shapes stay convex.
use serde_json::{Value, json};
use std::f64::consts::{FRAC_PI_2, PI};

type Rgb = [f64; 3];
const NIGHT: (u32, u32) = (0x080B22, 0x231C4E);
/// Share of the daylight gone, sky top, sky bottom.
const DAYLIGHT: [(f64, u32, u32); 6] = [
    (0., 0x28508A, 0xD98A4C),
    (0.16, 0x1F62AC, 0x5FA0D0),
    (0.47, 0x1859A6, 0x4E9BD4),
    (0.74, 0x1C5F8C, 0x4FA79C),
    (0.9, 0x25597F, 0xC98F55),
    (1., 0x3E2A66, 0xD85F78),
];
/// Minutes before sunrise.
const DAWN: [(f64, u32, u32); 4] = [
    (0., 0x28508A, 0xD98A4C),
    (77., 0x1A2352, 0xA8553F),
    (110., 0x0B1030, 0x33265F),
    (120., NIGHT.0, NIGHT.1),
];
/// Minutes after sunset.
const DUSK: [(f64, u32, u32); 4] = [
    (0., 0x3E2A66, 0xD85F78),
    (37., 0x1D1A4A, 0x8A3F78),
    (92., 0x10123A, 0x40307C),
    (120., NIGHT.0, NIGHT.1),
];

pub struct Stop {
    pub minute: f64,
    pub color: &'static str,
    pub next: bool,
}
/// The day in minutes from midnight. Polar days without a sunrise or sunset use 6:00 and 18:00.
pub struct Day {
    noon: f64,
    half: f64,
    now: f64,
}
impl Day {
    pub fn new(sunrise: Option<f64>, sunset: Option<f64>, now: f64) -> Self {
        let (rise, set) = sunrise.zip(sunset).unwrap_or((360., 1080.));
        let length = (set - rise).rem_euclid(1440.);
        Self {
            noon: rise + length / 2.,
            // Keeps four hours of night, so dawn and dusk never overlap.
            half: (length / 2.).clamp(60., 600.),
            now,
        }
    }
    fn from_noon(&self, minute: f64) -> f64 {
        (minute - self.noon + 720.).rem_euclid(1440.) - 720.
    }
    fn is_light(&self) -> bool {
        self.from_noon(self.now).abs() < self.half
    }
    /// 1 at noon, 0 at sunrise and sunset, shallow below the horizon at night.
    fn height(&self, minute: f64) -> f64 {
        let d = self.from_noon(minute).abs();
        if d <= self.half {
            (d / self.half * FRAC_PI_2).cos()
        } else {
            -0.4 * ((d - self.half) / (720. - self.half) * FRAC_PI_2).sin()
        }
    }
    fn sky(&self) -> (Rgb, Rgb) {
        let d = self.from_noon(self.now);
        if d.abs() < self.half {
            blend(&DAYLIGHT, (d + self.half) / (2. * self.half))
        } else if d < 0. {
            blend(&DAWN, -d - self.half)
        } else {
            blend(&DUSK, d - self.half)
        }
    }
}
fn rgb(c: u32) -> Rgb {
    [c >> 16, c >> 8 & 255, c & 255].map(f64::from)
}
fn mix(a: Rgb, b: Rgb, t: f64) -> Rgb {
    std::array::from_fn(|i| a[i] + (b[i] - a[i]) * t)
}
fn hex(c: Rgb) -> String {
    let [r, g, b] = c.map(|v| v.round() as u8);
    format!("#{r:02X}{g:02X}{b:02X}")
}
fn blend(stops: &[(f64, u32, u32)], at: f64) -> (Rgb, Rgb) {
    for pair in stops.windows(2) {
        let (a, b) = (pair[0], pair[1]);
        if at <= b.0 {
            let t = ((at - a.0) / (b.0 - a.0)).max(0.);
            return (mix(rgb(a.1), rgb(b.1), t), mix(rgb(a.2), rgb(b.2), t));
        }
    }
    let last = stops[stops.len() - 1];
    (rgb(last.1), rgb(last.2))
}
fn r(v: f64) -> f64 {
    (v * 10.).round() / 10.
}
pub fn rect(x: f64, y: f64, w: f64, h: f64, radius: f64, fill: &str) -> Value {
    json!({"type":"rect","x":r(x),"y":r(y),"w":r(w),"h":r(h),"radius":radius,"fill":fill})
}
pub fn circle(x: f64, y: f64, radius: f64, fill: &str) -> Value {
    json!({"type":"circle","x":r(x),"y":r(y),"r":r(radius),"fill":fill})
}
/// `y` is the middle of the text.
pub fn label(x: f64, y: f64, text: &str, size: u8, color: &str, anchor: &str, bold: bool) -> Value {
    json!({"type":"text","x":r(x),"y":r(y),"text":text,"size":size,"color":color,"anchor":anchor,"bold":bold})
}
/// A lighter version of a prayer's colour, readable on the sky and on dark cards.
pub fn tint(color: &str) -> String {
    let c = u32::from_str_radix(color.trim_start_matches('#'), 16).unwrap_or(0xFFFFFF);
    hex(mix(rgb(c), [255.; 3], 0.62))
}

/// The landscape without any words, for a `w` by `h` canvas. Tiles and page banners have no
/// room for the day's path, so they pass a free spot where the sun or moon stays instead.
pub fn draw(w: f64, h: f64, day: &Day, stops: &[Stop], spot: Option<(f64, f64)>) -> Vec<Value> {
    let path = spot.is_none();
    let tile = !path && w < 200.;
    let (k, water, amp): (f64, f64, f64) = if tile {
        (w / 336., 0.9, 0.)
    } else if h > 150. {
        (1., 0.75, 68.)
    } else {
        (0.7, 0.8, 40.)
    };
    let horizon = (h * water).round();
    let (top, bottom) = day.sky();
    let near = hex(mix(top, rgb(0x05060F), 0.62));
    let far = hex(mix(bottom, rgb(0x0A0C1E), 0.45));
    let x = |minute: f64| w * minute.rem_euclid(1440.) / 1440.;
    let y = |minute: f64| horizon - amp * day.height(minute);
    let mut s = vec![];

    // Thin bands follow the rounded corners; thicker ones are enough between them.
    let corner = if tile { 7. } else { 10. };
    let inset = |dy: f64| corner - (corner * corner - (corner - dy).powi(2)).sqrt();
    let mut at = 0f64;
    while at < horizon {
        let step: f64 = if at < corner { 1. } else { 4. };
        let edge = if at < corner { inset(at + 0.5) } else { 0. };
        let fill = hex(mix(top, bottom, (at / horizon).powf(1.5)));
        let height = (step + 1.).min(horizon - at);
        s.push(rect(edge, at, w - 2. * edge, height, 0., &fill));
        at += step;
    }
    let light = day.is_light();
    // The wide tile is too short for a mosque or stars: its words would sit on them.
    let roomy = h > 50.;
    if roomy && !light && day.from_noon(day.now).abs() > day.half + 25. {
        for i in 0..if tile { 5 } else { (34. * k * k) as u32 } {
            let i = f64::from(i);
            let fill = if i % 3. == 0. {
                "#FFFFFFCC"
            } else {
                "#FFFFFF66"
            };
            let size = if i % 4. == 0. { 1.2 } else { 0.7 };
            let sx = 6. + (i * 97.3 + 13.) % (w - 12.);
            // A tile is mostly words on the left, so its few stars stay on the right.
            let sx = if tile { w * 0.45 + sx / 2. } else { sx };
            s.push(circle(
                sx,
                6. + (i * 41.7) % (horizon - 40. * k).max(8.),
                size,
                fill,
            ));
        }
    }
    let mut below = vec![];
    let step = if k == 1. { 24 } else { 36 };
    let end = if path { 1440 } else { 0 };
    for minute in (step / 2..end).step_by(step).map(|m| m as f64) {
        let gone = minute <= day.now.rem_euclid(1440.);
        let fill = if gone { "#FFFFFFD9" } else { "#FFFFFF59" };
        let dot = circle(x(minute), y(minute), 1.1, fill);
        if y(minute) <= horizon {
            &mut s
        } else {
            &mut below
        }
        .push(dot);
    }
    let (sx, sy) = spot.unwrap_or((x(day.now), y(day.now)));
    if light {
        let size = if tile { 5. } else { 10. * k };
        s.push(circle(sx, sy, size * 1.7, "#FFE2A038"));
        s.push(circle(sx, sy, size, "#FFD36B"));
    }

    // On a wide page the mosque keeps its shape and the far city repeats. It stands in the
    // middle, or on the right of a banner, whose words are on the left.
    let wide = !tile && w > 400.;
    let unit = if wide { k } else { w / 336. };
    let start = (w - 336. * unit) / if path { 2. } else { 1. };
    let px = |v: f64| start + v * unit;
    let copies: &[f64] = if wide {
        &[-672., -336., 0., 336.]
    } else {
        &[0.]
    };
    let dome = |v: f64, width: f64, wall: f64, fill: &str| {
        let (cx, width, foot) = (px(v), width * k, horizon - wall * k);
        // Two arcs meeting in a point.
        let mut points = vec![];
        for i in 0..=8 {
            let a = PI / 3. * f64::from(i) / 8.;
            points.push((a.cos() - 0.5, a.sin()));
        }
        let mirrored: Vec<_> = points.iter().rev().skip(1).map(|p| (-p.0, p.1)).collect();
        points.extend(mirrored);
        let points: Vec<_> = points
            .into_iter()
            .map(|(dx, dy)| [r(cx + dx * width), r(foot - dy * width * 0.8)])
            .collect();
        [
            rect(cx - width / 2., foot - 0.5, width, wall * k + 0.5, 0., fill),
            json!({"type":"polygon","points":points,"fill":fill}),
        ]
    };
    for (v, width, tall) in [
        (0., 34., 9.),
        (34., 28., 14.),
        (62., 40., 7.),
        (128., 34., 12.),
        (162., 44., 8.),
        (206., 30., 15.),
        (262., 36., 8.),
        (298., 38., 13.),
    ] {
        for copy in copies {
            let from = px(v + copy).clamp(0., w);
            let to = (px(v + copy + width) + 0.5).clamp(0., w);
            if to > from {
                s.push(rect(
                    from,
                    horizon - tall * k,
                    to - from,
                    tall * k,
                    0.,
                    &far,
                ));
            }
        }
    }
    for (v, width, wall) in [(48., 16., 14.), (221., 18., 15.), (316., 14., 13.)] {
        for copy in copies {
            if (width..w - width / 2.).contains(&px(v + copy)) {
                s.extend(dome(v + copy, width, wall, &far));
            }
        }
    }
    if roomy {
        for (v, width, wall) in [(92., 34., 16.), (66., 14., 10.), (118., 14., 10.)] {
            s.extend(dome(v, width, wall, &near));
        }
        s.push(rect(
            px(92.) - 0.6,
            horizon - 50. * k,
            1.2,
            10. * k,
            0.,
            &near,
        ));
        let tower = px(140.);
        s.push(rect(
            tower - 3. * k,
            horizon - 44. * k,
            6. * k,
            44. * k,
            0.,
            &near,
        ));
        s.push(rect(
            tower - 5. * k,
            horizon - 34. * k,
            10. * k,
            2.5 * k,
            0.,
            &near,
        ));
        s.push(json!({"type":"polygon","fill":near,"points":[
        [r(tower - 3. * k), r(horizon - 43.5 * k)],[r(tower), r(horizon - 55. * k)],[r(tower + 3. * k), r(horizon - 43.5 * k)]]}));
    }
    for i in 0..6 {
        s.extend(dome(190. + f64::from(i) * 13., 11., 7., &near));
    }
    if roomy && !light {
        for v in [84., 92., 100.] {
            s.push(rect(
                px(v) - 1.5 * k,
                horizon - 11. * k,
                3. * k,
                7. * k,
                1.5,
                "#FFC871",
            ));
        }
    }
    // Water, down to the rounded bottom corners.
    let ground = (h - horizon - corner).max(0.);
    s.push(rect(0., horizon, w, ground, 0., &near));
    for i in 0..corner as u32 {
        let edge = inset(corner - f64::from(i) - 0.5);
        s.push(rect(
            edge,
            h - corner + f64::from(i),
            w - 2. * edge,
            1.,
            0.,
            &near,
        ));
    }
    let glow = if light {
        "#FFD36B"
    } else {
        stops.iter().find(|p| p.next).map_or("#FFFFFF", |p| p.color)
    };
    for i in 0..if tile { 0 } else { 4 } {
        let i = f64::from(i);
        let (left, right) = (sx - (20. - i * 3.) * k, sx + (20. - i * 3.) * k);
        let (left, right) = (left.max(2.), right.min(w - 2.));
        let row = horizon + 4. + i * if k == 1. { 8. } else { 4. };
        let fill = format!("{glow}{:02X}", (130. - i * 25.) as u8);
        s.push(rect(left, row, right - left, 1.4, 0., &fill));
    }
    s.extend(below);
    for p in stops.iter().filter(|_| path) {
        let (cx, cy) = (x(p.minute), y(p.minute));
        if p.next {
            s.push(json!({"type":"circle","x":r(cx),"y":r(cy),"r":r(8. * k),"stroke":p.color,"width":1.5}));
        }
        s.push(circle(cx, cy, 5.2 * k, "#FFFFFF"));
        s.push(circle(cx, cy, 4. * k, p.color));
    }
    if !light {
        // The bite out of the crescent takes the colour behind it.
        let behind = if sy < horizon {
            hex(mix(top, bottom, (sy / horizon).max(0.).powf(1.5)))
        } else {
            near
        };
        let size = if tile { 5. } else { 8. * k };
        let sx = sx.clamp(size + 1., w - size - 1.);
        s.push(circle(sx, sy, size, "#F3EEDC"));
        s.push(circle(
            sx + 0.44 * size,
            sy - 0.31 * size,
            0.82 * size,
            &behind,
        ));
    }
    s
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sun_is_up_between_sunrise_and_sunset_only() {
        let day = |now| Day::new(Some(417.), Some(1068.), now);
        assert!(!day(400.).is_light() && day(430.).is_light());
        assert!(day(1050.).is_light() && !day(1080.).is_light());
        assert!(day(0.).height(742.5) > 0.99);
        assert!(day(0.).height(417.).abs() < 0.001);
        assert!(day(0.).height(0.) < 0.);
        assert_eq!(day(1439.).sky(), (rgb(NIGHT.0), rgb(NIGHT.1)));
    }

    #[test]
    fn every_minute_draws_inside_the_canvas_even_at_the_poles() {
        // Normal, sunset after midnight, a very short day, no sunrise at all.
        for (rise, set) in [
            (Some(417.), Some(1068.)),
            (Some(150.), Some(1450.)),
            (Some(700.), Some(730.)),
            (None, None),
        ] {
            for now in 0..1440 {
                let day = Day::new(rise, set, f64::from(now));
                let stops = [Stop {
                    minute: 1450.,
                    color: "#9D7CFF",
                    next: true,
                }];
                for (w, h, spot) in [
                    (332., 218., None),
                    (256., 112., None),
                    (536., 218., None),
                    (536., 112., Some((386., 26.))),
                    (104., 36., Some((92., 24.))),
                    (104., 78., Some((90., 14.))),
                ] {
                    for shape in draw(w, h, &day, &stops, spot) {
                        for (key, limit) in [("x", w), ("y", h)] {
                            if let Some(v) = shape[key].as_f64() {
                                assert!((0. ..=limit).contains(&v), "{now}: {shape}");
                            }
                        }
                        assert!(!shape.to_string().contains("null"), "{now}: {shape}");
                    }
                }
            }
        }
    }
}
