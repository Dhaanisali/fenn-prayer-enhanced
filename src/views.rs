use crate::{
    App, Model, REMIND,
    scene::{self, Day, Stop, label, rect, tint},
    times::{self, DAY, Next, PRAYERS},
};
use serde_json::{Value, json};
use std::time::Instant;
const GOLD: &str = "#E3B341";
const GREEN: &str = "#3FB950";
const BLUE: &str = "#4EA8FF";
const ROSE: &str = "#E06C9F";
const ORANGE: &str = "#F0883E";
const TEAL: &str = "#2DBBA6";
const VIOLET: &str = "#9D7CFF";
const GREY: &str = "#8B95A7";

fn text(s: impl AsRef<str>, size: &str, color: &str, bold: bool) -> Value {
    json!({"type":"text","text":s.as_ref(),"size":size,"color":color,"bold":bold})
}
fn cap(s: impl AsRef<str>) -> Value {
    text(s, "small", "dim", false)
}
fn strong(s: impl AsRef<str>) -> Value {
    text(s, "body", "text", true)
}
fn note(s: impl AsRef<str>, tone: &str) -> Value {
    json!({"type":"text","text":s.as_ref(),"size":"small","color":tone,"wrap":true})
}
fn mono(s: impl AsRef<str>, size: &str, color: &str, bold: bool) -> Value {
    let mut v = text(s, size, color, bold);
    v["mono"] = true.into();
    v
}
fn icon(name: &str, size: u8, color: &str) -> Value {
    json!({"type":"icon","icon":name,"size":size,"color":color,"fill":true})
}
fn badge(name: &str, color: &str, size: u8) -> Value {
    let r = f64::from(size) / 2.;
    json!({"type":"canvas","width":size,"height":size,"shapes":[
        {"type":"circle","x":r,"y":r,"r":r,"fill":format!("{color}2E")},
        {"type":"icon","x":r,"y":r,"icon":name,"size":(f64::from(size)*0.54) as u8,"color":color,"fill":true}]})
}
fn style(n: &str) -> (&'static str, &'static str, &'static str) {
    match n {
        "Fajr" => ("sun-horizon", ORANGE, "orange"),
        "Sunrise" => ("sun-dim", GOLD, "yellow"),
        "Dhuhr" => ("sun", BLUE, "blue"),
        "Asr" => ("cloud-sun", TEAL, "teal"),
        "Maghrib" => ("moon", ROSE, "pink"),
        _ => ("moon-stars", VIOLET, "purple"),
    }
}
fn prayer_badge(n: &str, size: u8, dim: bool) -> Value {
    let (i, c, _) = style(n);
    badge(i, if dim { GREY } else { c }, size)
}
fn line(mut left: Vec<Value>, right: Vec<Value>, gap: u8) -> Value {
    left.push(json!({"type":"spacer"}));
    left.extend(right.into_iter().filter(|n| !n.is_null()));
    json!({"type":"row","children":left,"gap":gap,"align":"center"})
}
fn column(nodes: Vec<Value>, gap: u8) -> Value {
    json!({"type":"column","children":nodes,"gap":gap})
}
fn card(nodes: Vec<Value>, gap: u8, pad: u8) -> Value {
    let mut nodes: Vec<_> = nodes.into_iter().filter(|v| !v.is_null()).collect();
    // Fenn stretches rows placed directly beneath a card header.
    if nodes.get(1).is_some_and(|node| node["type"] == "row") {
        let rows = nodes.split_off(1);
        nodes.push(column(rows, gap));
    }
    json!({"type":"card","children":nodes,"gap":gap,"padding":pad})
}
fn grid(nodes: Vec<Value>, columns: u8) -> Value {
    json!({"type":"grid","columns":columns,"children":nodes,"gap":8})
}
fn words(title: impl AsRef<str>, subtitle: impl AsRef<str>) -> Value {
    column(vec![strong(title), cap(subtitle)], 0)
}
fn button(id: impl AsRef<str>, label: &str, icon: &str, primary: bool, wide: bool) -> Value {
    let mut v = json!({"type":"button","id":id.as_ref(),"icon":icon});
    if !label.is_empty() {
        v["label"] = label.into();
    }
    if primary {
        v["primary"] = true.into();
    }
    if wide {
        v["width"] = 0.into();
    }
    v
}
fn toggle(id: &str, on: bool) -> Value {
    json!({"type":"toggle","id":id,"value":on})
}
fn section(name: &str, glyph: &str, color: &str, right: Vec<Value>) -> Value {
    line(vec![badge(glyph, color, 24), strong(name)], right, 8)
}
/// A heading, a line and its rows, like Today's prayers.
fn group(heading: Value, rows: Vec<Value>) -> Value {
    let rows = std::iter::once(json!({"type":"divider"})).chain(rows);
    card(vec![heading, column(rows.collect(), 10)], 12, 12)
}
/// Text drawn on a canvas neither wraps nor shrinks.
fn clip(s: &str, max: usize) -> String {
    if s.chars().count() <= max {
        return s.into();
    }
    s.chars().take(max - 1).chain(['…']).collect()
}
fn setting(name: &str, detail: &str, control: Value, glyph: &str, color: &str) -> Value {
    let mut v = vec![text(name, "body", "text", false)];
    if !detail.is_empty() {
        v.push(cap(detail));
    }
    line(
        vec![badge(glyph, color, 30), column(v, 0)],
        vec![control],
        8,
    )
}
fn ring(frac: f64, label: impl AsRef<str>, size: u8, color: &str) -> Value {
    json!({"type":"ring","value":frac,"label":label.as_ref(),"size":size,"color":color})
}
fn item(
    id: impl AsRef<str>,
    title: impl AsRef<str>,
    subtitle: impl AsRef<str>,
    icon: &str,
) -> Value {
    json!({"id":id.as_ref(),"title":title.as_ref(),"subtitle":subtitle.as_ref(),"icon":icon})
}
fn banner(title: &str, detail: &str, action: Value, style: (&str, &str)) -> Value {
    let (glyph, color) = style;
    let mut nodes = vec![
        line(vec![badge(glyph, color, 28), strong(title)], vec![], 10),
        note(detail, "dim"),
    ];
    if !action.is_null() {
        nodes.push(line(vec![action], vec![], 8));
    }
    card(nodes, 8, 12)
}
fn page(id: &str, header: Value, blocks: Vec<Value>) -> Value {
    let mut children = vec![header];
    children.extend(blocks);
    json!({"type":"column","id":id,"scroll":true,"justify":"start","children":[
      {"type":"row","children":[{"type":"column","children":children,"gap":12,"justify":"start"},{"type":"spacer","size":10}]}]})
}
impl App {
    fn header(&self, title: &str, subtitle: &str, glyph: &str, tone: &str) -> Value {
        line(
            vec![
                badge(glyph, tone, 38),
                column(vec![text(title, "title", "text", true), cap(subtitle)], 0),
            ],
            vec![],
            10,
        )
    }
    fn prayer_rows(&self, m: &Model) -> Vec<Value> {
        let mut rows = vec![];
        for (index, p) in PRAYERS.into_iter().enumerate() {
            let at = m.today.get(p).copied();
            let current = m.current == Some(p);
            let next = m
                .next
                .is_some_and(|n| n.name == p && n.at.div_euclid(DAY) == m.day);
            let passed = at.is_some_and(|t| t <= m.now) && !current;
            let highlight = current || next;
            let (_, _, color) = style(p);
            let end = if p == "Fajr" {
                m.today.get("Sunrise").copied()
            } else if let Some(next) = PRAYERS.get(index + 1) {
                m.today.get(next).copied()
            } else {
                m.next.filter(|n| n.name == "Fajr").map(|n| n.at)
            };
            let status = if current {
                end.map_or_else(
                    || "Now".into(),
                    |t| format!("Now · until {}", self.clock(Some(t))),
                )
            } else if next {
                format!(
                    "Up next · in {}",
                    times::countdown(at.unwrap_or(m.now) - m.now, false)
                )
            } else if passed {
                "Passed".into()
            } else if at.is_none() {
                "Set a location to see times".into()
            } else {
                "Upcoming".into()
            };
            let tone = if current {
                "green"
            } else if next {
                color
            } else {
                "dim"
            };
            let mut right = vec![];
            if passed {
                right.push(icon("check-circle", 14, "dim"));
            }
            right.push(mono(
                self.clock(at),
                "body",
                if highlight {
                    color
                } else if passed {
                    "dim"
                } else {
                    "text"
                },
                highlight,
            ));
            let label = text(
                self.name(p, m.day),
                "body",
                if passed { "dim" } else { "text" },
                true,
            );
            let label = column(vec![label, text(status, "small", tone, highlight)], 0);
            let row = line(
                vec![
                    prayer_badge(p, if highlight { 34 } else { 30 }, passed),
                    label,
                ],
                right,
                10,
            );
            rows.push(if highlight {
                card(vec![row], 8, 8)
            } else {
                row
            });
            if p == "Fajr"
                && self.settings.show_sunrise
                && let Some(&at) = m.today.get("Sunrise")
            {
                let left = vec![
                    badge("sun-dim", GOLD, 22),
                    cap(self.name("Sunrise", m.day)),
                    cap("· Fajr time ends"),
                ];
                rows.push(line(
                    left,
                    vec![mono(self.clock(Some(at)), "small", "dim", false)],
                    8,
                ));
            }
        }
        rows
    }
    fn dashboard(&self, m: &Model) -> Value {
        let (location, description, color) = if let Some(p) = self.place() {
            (
                p.name.as_str(),
                if m.guess {
                    "PC time zone"
                } else if self.actual_auto() {
                    "Approximate"
                } else if self.settings.auto {
                    "Saved city"
                } else {
                    "Selected city"
                },
                if m.guess {
                    "orange"
                } else if self.actual_auto() {
                    "teal"
                } else {
                    "green"
                },
            )
        } else {
            ("No location", "Set your city", "orange")
        };
        let where_ = card(
            vec![line(
                vec![
                    badge(
                        "map-pin",
                        if self.place().is_some() { ROSE } else { ORANGE },
                        32,
                    ),
                    column(
                        vec![strong(location), text(description, "small", color, true)],
                        0,
                    ),
                ],
                vec![],
                10,
            )],
            8,
            10,
        );
        let date = card(
            vec![line(
                vec![
                    badge("calendar-blank", GREEN, 32),
                    words(self.hijri(m.day), times::gregorian(m.day)),
                ],
                vec![],
                10,
            )],
            8,
            10,
        );
        let mut blocks = vec![];
        if let Some((title, detail, _)) = &self.notice {
            blocks.push(banner(
                title,
                detail,
                button("notice:close", "OK", "check", false, false),
                ("info", &self.accent),
            ));
        }
        if let Some((n, _)) = self.alert {
            blocks.push(banner(
                &format!("It's time for {}", times::name(n, false, m.day)),
                &format!(
                    "The prayer time began at {}.",
                    self.clock(m.today.get(n).copied())
                ),
                button("alert:dismiss", "Dismiss", "check", false, false),
                ("alarm", GREEN),
            ));
        }
        if self.place().is_none() {
            let message = self.errors.get("ip").map_or_else(
                || {
                    if self.pending.contains("ip") {
                        "Finding your approximate location…"
                    } else {
                        "Detect your approximate location or search for your city."
                    }
                },
                String::as_str,
            );
            blocks.push(card(
                vec![
                    line(
                        vec![
                            badge("map-pin-line", ROSE, 36),
                            text("Set your location", "title", "text", true),
                        ],
                        vec![],
                        10,
                    ),
                    note(message, "dim"),
                    grid(
                        vec![
                            button("nav:location", "Search city", "map-trifold", true, true),
                            button("loc:detect", "Detect", "crosshair", false, true),
                        ],
                        2,
                    ),
                ],
                8,
                12,
            ));
        } else {
            blocks.extend(match m.next {
                Some(n) => {
                    let width = self.width.max(300) as f64;
                    vec![self.sky_card(m, n, width), self.prayer_strip(m, n, width)]
                }
                None => vec![banner(
                    "Prayer times unavailable here today",
                    "Try another calculation method in Settings.",
                    Value::Null,
                    ("warning", ORANGE),
                )],
            });
        }
        blocks.push(grid(vec![where_, date], 2));
        blocks.push(card(
            vec![
                section(
                    "Today's prayers",
                    "list-checks",
                    VIOLET,
                    vec![cap(times::method(self.settings.method).1)],
                ),
                column(
                    std::iter::once(json!({"type":"divider"}))
                        .chain(self.prayer_rows(m))
                        .collect(),
                    8,
                ),
            ],
            12,
            12,
        ));
        if m.guess {
            blocks.push(note(
                "Using this PC's time zone until the city's time zone can be looked up online.",
                "dim",
            ));
        }
        let greeting = match m.now.rem_euclid(DAY) / 3600 {
            0..=4 => "Peaceful night",
            5..=11 => "Good morning",
            12..=16 => "Good afternoon",
            _ => "Good evening",
        };
        page(
            "pg:home",
            self.header(greeting, "Assalamu alaikum", "moon-stars", &self.accent),
            blocks,
        )
    }
    fn tile_view(&self, m: &Model) -> Value {
        let mut tile = if let Some(n) = m.next {
            let day = n.at.div_euclid(DAY);
            let name = self.name(n.name, day);
            let time = self.clock(Some(n.at));
            let left = times::countdown(n.at - m.now, false);
            let tip = format!("{} at {time} · in {left}", times::name(n.name, false, day));
            let mut v = match self.tile.as_str() {
                "small" => {
                    let label: String = times::name(n.name, false, day).chars().take(3).collect();
                    let mut v = column(vec![ring(m.progress, label, 36, style(n.name).2)], 2);
                    v["align"] = "center".into();
                    v
                }
                size => {
                    let (w, h) = self.tile_size;
                    let color = style(n.name).1;
                    let (soft, white) = (tint(color), "#FFFFFF");
                    let left = format!("in {left}");
                    let large = size == "large";
                    let spot = if large {
                        (w - 14., 14.)
                    } else {
                        (w - 13., h - 13.)
                    };
                    let mut shapes = self.sky(m, w, h, Some(spot));
                    shapes.extend(if large {
                        vec![
                            label(8., 14., name, 14, white, "start", true),
                            label(8., 30., &time, 12, &soft, "start", true),
                            label(8., 45., &left, 11, white, "start", false),
                            rect(8., h - 6., w - 16., 2.5, 1., "#FFFFFF33"),
                            rect(
                                8.,
                                h - 6.,
                                ((w - 16.) * m.progress).max(2.5),
                                2.5,
                                1.,
                                color,
                            ),
                        ]
                    } else {
                        vec![
                            label(7., 11., name, 11, white, "start", true),
                            label(w - 6., 11., &time, 11, &soft, "end", true),
                            label(7., 25., &left, 10, white, "start", false),
                        ]
                    });
                    json!({"type":"canvas","width":w,"height":h,"shapes":shapes})
                }
            };
            v["tooltip"] = tip.into();
            v
        } else if self.tile == "small" {
            let mut v = column(vec![icon("moon-stars", 22, "accent")], 2);
            v["align"] = "center".into();
            v
        } else {
            column(
                vec![
                    line(
                        vec![
                            icon("moon-stars", 14, "accent"),
                            text("Prayer", "small", "text", true),
                        ],
                        vec![],
                        8,
                    ),
                    cap("Set location"),
                ],
                2,
            )
        };
        if tile["type"] == "column" {
            tile["justify"] = "center".into();
        }
        tile
    }
    fn bar_view(&self, m: &Model) -> Value {
        if !self.settings.taskbar {
            return json!({"type":"bar","segments":[]});
        }
        let menu = json!([
            {"id":"bar:open","label":"Open Prayer Companion","icon":"moon-stars"},
            {"id":"bar:location","label":"Choose city","icon":"map-pin"},
            {"id":"bar:settings","label":"Settings","icon":"gear"}]);
        let (segment, tip) = if let Some(n) = m.next {
            let day = n.at.div_euclid(DAY);
            let name = times::name(n.name, false, day);
            let time = self.clock(Some(n.at));
            if let Some((current, _)) = self.alert {
                let now = times::name(current, false, m.day);
                (
                    json!({"text":"Now","icon":style(current).0,"sub":format!("Time for {now}"),"color":"green","ring":1.0}),
                    format!("It's time for {now} · next {name} at {time} · Right-click for more"),
                )
            } else {
                let left = times::countdown(n.at - m.now, false);
                (
                    json!({"text":left,"icon":style(n.name).0,"sub":format!("{name} {time}"),"color":style(n.name).2,"ring":(m.progress*1000.).round()/1000.}),
                    format!(
                        "{name} at {time}{} · in {left} · Right-click for more",
                        if day != m.day { " tomorrow" } else { "" }
                    ),
                )
            }
        } else {
            (
                json!({"text":"Prayer","icon":"moon-stars","sub":"Set a city","color":"orange"}),
                "Prayer Companion · choose your city".into(),
            )
        };
        json!({"type":"bar","segments":[segment],"tooltip":tip,"menu":menu})
    }
    fn preview_view(&self, m: &Model) -> Value {
        if let Some(n) = m.next {
            let day = n.at.div_euclid(DAY);
            let left = times::countdown(n.at - m.now, false);
            let soft = tint(style(n.name).1);
            let when = if day == m.day { "" } else { " · tomorrow" };
            let mut sky = self.sky(m, 256., 112., None);
            sky.extend([
                label(
                    11.,
                    15.,
                    &format!("Next prayer{when}"),
                    11,
                    &soft,
                    "start",
                    false,
                ),
                label(
                    11.,
                    34.,
                    self.name(n.name, day),
                    20,
                    "#FFFFFF",
                    "start",
                    true,
                ),
                label(
                    245.,
                    34.,
                    &self.clock(Some(n.at)),
                    16,
                    "#FFFFFF",
                    "end",
                    true,
                ),
            ]);
            column(
                vec![
                    json!({"type":"canvas","width":256,"height":112,"shapes":sky}),
                    line(
                        vec![text(format!("Starts in {left}"), "small", "text", false)],
                        vec![cap(self.place().map_or("", |p| p.name.as_str()))],
                        8,
                    ),
                ],
                6,
            )
        } else {
            // Fenn measures a card of rows about 30 px short, so it needs room below.
            let view = column(
                vec![
                    line(
                        vec![
                            badge("moon-stars", &self.accent, 26),
                            strong("Prayer Companion"),
                        ],
                        vec![],
                        8,
                    ),
                    note(
                        "Click to choose your city and see today's prayer times.",
                        "dim",
                    ),
                ],
                6,
            );
            column(vec![view, json!({"type":"spacer","size":40})], 0)
        }
    }
    fn sky(&self, m: &Model, w: f64, h: f64, spot: Option<(f64, f64)>) -> Vec<Value> {
        let minute = |at: i64| (at - m.day * DAY).div_euclid(60) as f64;
        let time = |p: &str| m.today.get(p).map(|&at| minute(at));
        let stops: Vec<_> = PRAYERS
            .into_iter()
            .filter_map(|p| {
                Some(Stop {
                    minute: time(p)?,
                    color: style(p).1,
                    next: m.next.is_some_and(|n| n.name == p),
                })
            })
            .collect();
        let day = Day::new(time("Sunrise"), time("Maghrib"), minute(m.now));
        scene::draw(w, h, &day, &stops, spot)
    }
    fn sky_card(&self, m: &Model, n: Next, width: f64) -> Value {
        let day = n.at.div_euclid(DAY);
        let color = style(n.name).1;
        let soft = tint(color);
        let when = if day == m.day { "" } else { " · tomorrow" };
        let left = times::countdown(n.at - m.now, self.settings.seconds);
        let place = clip(self.place().map_or("", |p| &p.name), 25);
        let mut sky = self.sky(m, width, 218., None);
        sky.extend([
            label(
                14.,
                19.,
                &format!("Next prayer{when}"),
                12,
                &soft,
                "start",
                false,
            ),
            label(
                14.,
                43.,
                self.name(n.name, day),
                26,
                "#FFFFFF",
                "start",
                true,
            ),
            label(
                14.,
                66.,
                &self.clock(Some(n.at)),
                13,
                "#FFFFFF",
                "start",
                false,
            ),
            label(width - 14., 19., "Starts in", 12, &soft, "end", false),
            label(width - 14., 42., &left, 20, "#FFFFFF", "end", true),
            label(width - 14., 66., &place, 12, "#FFFFFF", "end", false),
            rect(14., 205., width - 28., 4., 2., "#FFFFFF33"),
            rect(
                14.,
                205.,
                ((width - 28.) * m.progress).max(4.),
                4.,
                2.,
                color,
            ),
        ]);
        json!({"type":"canvas","width":width,"height":218,"shapes":sky})
    }
    /// The five prayers side by side, on one canvas so the columns line up.
    fn prayer_strip(&self, m: &Model, n: Next, total: f64) -> Value {
        let width = total / PRAYERS.len() as f64;
        let mut shapes = vec![];
        for (i, p) in PRAYERS.into_iter().enumerate() {
            let (glyph, color, _) = style(p);
            let next = p == n.name;
            let current = m.current == Some(p);
            let tomorrow = next && n.at.div_euclid(DAY) != m.day;
            let at = if next {
                Some(n.at)
            } else {
                m.today.get(p).copied()
            };
            let passed = !next && !current && at.is_some_and(|t| t <= m.now);
            let (left, x) = (width * i as f64, width * (i as f64 + 0.5));
            if next || current {
                let mut frame = rect(left + 2., 1., width - 4., 90., 10., &format!("{color}26"));
                if next {
                    frame["stroke"] = format!("{color}80").into();
                    frame["width"] = 1.into();
                }
                shapes.push(frame);
            }
            let (glyph, color) = if passed {
                ("check", GREY)
            } else {
                (glyph, color)
            };
            let ink = if passed { "dim" } else { "text" };
            shapes.extend([
                scene::circle(x, 22., 14., &format!("{color}2E")),
                json!({"type":"icon","x":x,"y":22,"icon":glyph,"size":15,"color":color,"fill":!passed}),
                label(x, 47., self.name(p, m.day), 12, ink, "center", false),
                label(x, 63., &self.clock(at), 12, ink, "center", true),
            ]);
            let status = if current {
                Some(("Now", GREEN))
            } else if tomorrow {
                Some(("Tomorrow", color))
            } else if next {
                Some(("Next", color))
            } else {
                None
            };
            if let Some((word, tone)) = status {
                shapes.push(label(x, 80., word, 11, tone, "center", true));
            }
        }
        json!({"type":"canvas","width":total,"height":92,"shapes":shapes})
    }
    /// The top of the Location and Settings pages: the sky as it is now, with words on it.
    fn sky_banner(&self, m: &Model, title: &str, subtitle: &str, extra: Vec<Value>) -> Value {
        let width = self.width.max(300) as f64;
        let mut sky = self.sky(m, width, 112., Some((width - 150., 26.)));
        let white = "#FFFFFF";
        sky.push(label(14., 30., &clip(title, 22), 22, white, "start", true));
        sky.push(label(
            14.,
            56.,
            &clip(subtitle, 44),
            12,
            white,
            "start",
            false,
        ));
        sky.extend(extra);
        json!({"type":"canvas","width":width,"height":112,"shapes":sky})
    }
    fn sunrise_note(&self, m: &Model) -> Vec<Value> {
        match m.today.get("Sunrise") {
            Some(&at) if self.settings.show_sunrise => vec![
                icon("sun-dim", 14, "yellow"),
                cap(self.name("Sunrise", m.day)),
                cap(self.clock(Some(at))),
            ],
            _ => vec![],
        }
    }
    fn popup_view(&self, m: &Model) -> Value {
        let Some(n) = m.next else {
            return column(
                vec![
                    note("Choose your city to see today's prayer times.", "dim"),
                    button("bar:location", "Choose city", "map-trifold", true, true),
                ],
                10,
            );
        };
        let mut nodes = vec![];
        if let Some((now, _)) = self.alert {
            nodes.push(banner(
                &format!("It's time for {}", times::name(now, false, m.day)),
                "",
                button("alert:dismiss", "Dismiss", "check", false, false),
                ("alarm", GREEN),
            ));
        }
        nodes.extend([
            self.sky_card(m, n, 332.),
            self.prayer_strip(m, n, 332.),
            line(
                self.sunrise_note(m),
                vec![icon("calendar-blank", 14, "green"), cap(self.hijri(m.day))],
                6,
            ),
            button("bar:open", "Open full page", "house", false, true),
        ]);
        column(nodes, 10)
    }
    fn location(&self, m: &Model) -> Value {
        let s = &self.settings;
        let mut blocks = if let Some(p) = self.place() {
            let (mode, color, description) = if self.actual_auto() {
                (
                    "Automatic",
                    TEAL,
                    "Approximate location from your internet connection.",
                )
            } else if s.auto {
                (
                    "Saved city",
                    ORANGE,
                    "Automatic location isn't available yet, so your saved city is used.",
                )
            } else {
                ("Selected", GREEN, "You chose this city.")
            };
            let subtitle = [p.region.as_str(), p.country.as_str()]
                .into_iter()
                .filter(|s| !s.is_empty())
                .collect::<Vec<_>>()
                .join(", ");
            let sign = if m.offset < 0 { "-" } else { "+" };
            let off = m.offset.abs();
            let zone = if m.guess {
                "this PC's time zone until the city's can be looked up"
            } else if self.actual_auto() {
                "this PC's time zone"
            } else {
                "the city's time zone"
            };
            let zone_time = format!(
                "UTC{sign}{:02}:{:02} · {:.2}, {:.2}",
                off / 3600,
                off % 3600 / 60,
                p.lat,
                p.lon
            );
            let right = self.width.max(300) as f64 - 14.;
            let extra = vec![
                label(right, 26., mode, 12, &tint(color), "end", true),
                label(14., 101., &zone_time, 11, "#FFFFFF", "start", false),
            ];
            vec![
                self.sky_banner(m, &p.name, &subtitle, extra),
                note(format!("{description} Times use {zone}."), "dim"),
            ]
        } else {
            vec![
                self.sky_banner(m, "Location", "Choose where you pray", vec![]),
                banner(
                    "No location selected",
                    "Search for your city below, or turn on automatic location.",
                    Value::Null,
                    ("map-pin-line", ORANGE),
                ),
            ]
        };
        let mut auto = vec![
            section(
                "Automatic location",
                "crosshair",
                TEAL,
                vec![toggle("loc:auto", s.auto)],
            ),
            note(
                "Uses your IP address, so it finds your city, not your street.",
                "dim",
            ),
        ];
        if self.pending.contains("ip") {
            auto.push(note("Detecting your location…", "dim"));
        } else if let Some(e) = self.errors.get("ip") {
            auto.extend([
                note(
                    format!("{e} Your saved or searched city is used meanwhile."),
                    "orange",
                ),
                line(
                    vec![button(
                        "loc:detect",
                        "Try again",
                        "arrow-clockwise",
                        false,
                        false,
                    )],
                    vec![],
                    8,
                ),
            ]);
        } else if !s.auto {
            auto.push(note(
                "Automatic detection is off. The city you choose below is used.",
                "dim",
            ));
        } else if let Some(p) = &s.auto_place {
            auto.push(setting(
                "Detected location",
                &p.label(),
                button("loc:detect", "Refresh", "crosshair", false, false),
                "map-pin-area",
                TEAL,
            ));
        }
        let mut search = vec![
            section(
                "Find a city",
                "map-trifold",
                BLUE,
                if self.query.is_empty() {
                    vec![]
                } else {
                    vec![button("loc:clear", "Clear", "x", false, false)]
                },
            ),
            json!({"type":"input","id":"loc:search","value":self.query,"hint":"Type a city name and press Enter","width":self.width.saturating_sub(42).clamp(240,520)}),
        ];
        if self.search_due.is_some() || self.search_active == Some(self.query_token) {
            search.push(note(format!("Searching for “{}”…", self.query), "dim"));
        } else if let Some(e) = self.errors.get("search") {
            search.push(note(
                format!("{e} Check your connection and press Enter to retry."),
                "red",
            ));
        } else if let Some(results) = &self.results {
            if results.is_empty() {
                search.push(note(
                    format!("No cities match “{}”. Try another spelling.", self.query),
                    "dim",
                ));
            } else {
                search.push(cap(format!("{} results · choose one", results.len())));
                search.push(json!({"type":"list","items":results.iter().enumerate().map(|(i,p)|item(format!("res:{i}"),&p.name,
                    if p.tz.is_empty(){p.label()}else{format!("{} · {}",p.label(),p.tz)},"map-pin")).collect::<Vec<_>>() }));
            }
        } else if !self.query.is_empty() {
            search.push(note("Type at least two letters.", "dim"));
        }
        let heading = section(
            "Saved places",
            "bookmark-simple",
            GOLD,
            vec![cap(format!("{}/8", s.places.len()))],
        );
        let mut saved = vec![note(
            if s.places.is_empty() {
                "Cities you choose are kept here so you can switch quickly."
            } else {
                "Choose Use to switch city."
            },
            "dim",
        )];
        for (i, p) in s.places.iter().enumerate() {
            let selected = !self.actual_auto() && self.place().is_some_and(|x| x.same(p));
            let row = line(
                vec![
                    badge("map-pin", if selected { GREEN } else { GREY }, 30),
                    words(&p.name, p.label()),
                ],
                vec![
                    if selected {
                        text("Active", "small", "green", true)
                    } else {
                        button(format!("saved:{i}"), "Use", "check", false, false)
                    },
                    button(format!("forget:{i}"), "", "x-circle", false, false),
                ],
                8,
            );
            saved.push(if selected { card(vec![row], 8, 8) } else { row });
        }
        blocks.extend([
            card(auto, 8, 12),
            card(search, 8, 12),
            group(heading, saved),
        ]);
        let hero = blocks.remove(0);
        page("pg:location", hero, blocks)
    }
    fn dropdown(
        &self,
        key: &str,
        name: &str,
        hint: &str,
        appearance: (&str, &str),
        options: &[&str],
        selected: usize,
    ) -> Value {
        let (glyph, color) = appearance;
        let open = self.dropdown == key;
        let mut choice = button(
            format!("dd:{key}"),
            options.get(selected).copied().unwrap_or(""),
            "caret-up-down",
            open,
            false,
        );
        choice["tooltip"] = format!(
            "{} {}",
            if open { "Close" } else { "Choose" },
            name.to_lowercase()
        )
        .into();
        let row = setting(name, hint, choice, glyph, color);
        if !open {
            return row;
        }
        let items = options
            .iter()
            .enumerate()
            .map(|(i, v)| {
                let mut row = item(
                    format!("pick:{key}:{i}"),
                    v,
                    "",
                    if i == selected { "check-circle" } else { glyph },
                );
                if i == selected {
                    row["selected"] = true.into();
                }
                row
            })
            .collect::<Vec<_>>();
        column(vec![row, json!({"type":"list","items":items})], 6)
    }
    fn settings_view(&self, m: &Model) -> Value {
        let s = &self.settings;
        if self.sub == "method" {
            let items = times::METHODS
                .iter()
                .map(|&(id, name, fajr, isha, minutes)| {
                    let selected = id == s.method;
                    let detail = if minutes {
                        format!("Fajr {fajr}° · Isha {isha} min after Maghrib")
                    } else {
                        format!("Fajr {fajr}° · Isha {isha}°")
                    };
                    let mut row = item(
                        format!("method:{id}"),
                        name,
                        detail,
                        if selected {
                            "check-circle"
                        } else {
                            "calculator"
                        },
                    );
                    row["selected"] = selected.into();
                    if selected {
                        row["trailing"] = "Selected".into();
                    }
                    row
                })
                .collect::<Vec<_>>();
            return page(
                "pg:settings:method",
                self.sky_banner(
                    m,
                    "Calculation method",
                    "Choose the convention used where you live",
                    vec![],
                ),
                vec![
                    line(
                        vec![button("sub:back", "Back", "arrow-left", false, false)],
                        vec![],
                        8,
                    ),
                    json!({"type":"list","items":items}),
                    note(
                        "Times are calculated on this computer, so changing the method takes effect immediately and works offline. Umm Al-Qura uses Isha 90 minutes after Maghrib all year.",
                        "dim",
                    ),
                ],
            );
        }
        if self.sub == "adjust" {
            let row = |key: &str, name: &str, num: i64, unit: &str, glyph: &str, tone: &str| {
                line(
                    vec![badge(glyph, tone, 30), text(name, "body", "text", false)],
                    vec![
                        button(format!("adj:{key}:minus"), "", "minus", false, false),
                        mono(
                            if num == 0 {
                                format!("0 {unit}")
                            } else {
                                format!("{num:+} {unit}")
                            },
                            "body",
                            if num == 0 { "dim" } else { "accent" },
                            false,
                        ),
                        button(format!("adj:{key}:plus"), "", "plus", false, false),
                    ],
                    8,
                )
            };
            let mut rows = vec![note(
                "Minutes added to the calculated times (up to ±30).",
                "dim",
            )];
            rows.extend(PRAYERS.into_iter().map(|n| {
                row(
                    n,
                    self.name(n, m.day),
                    s.adjust.get(n).copied().unwrap_or(0),
                    "min",
                    style(n).0,
                    style(n).1,
                )
            }));
            let hijri = group(
                section("Hijri date", "calendar-blank", GREEN, vec![]),
                vec![
                    note(
                        format!(
                            "Use this if your local moon sighting differs. Today: {}",
                            self.hijri(m.day)
                        ),
                        "dim",
                    ),
                    row("hijri", "Day offset", s.hijri_adjust, "day", "moon", GREEN),
                ],
            );
            return page(
                "pg:settings:adjust",
                self.sky_banner(
                    m,
                    "Fine-tune times",
                    "Match your local mosque timetable",
                    vec![],
                ),
                vec![
                    line(
                        vec![button("sub:back", "Back", "arrow-left", false, false)],
                        vec![],
                        8,
                    ),
                    group(section("Prayer times", "clock", BLUE, vec![]), rows),
                    hijri,
                    line(
                        vec![button(
                            "adj:reset:all",
                            "Reset all",
                            "arrow-clockwise",
                            false,
                            false,
                        )],
                        vec![],
                        8,
                    ),
                ],
            );
        }
        let switch = |key: &str, on, label: &str, detail: &str, glyph: &str, color: &str| {
            setting(label, detail, toggle(key, on), glyph, color)
        };
        let display = group(
            section("Display", "eye", BLUE, vec![]),
            vec![
                self.dropdown(
                    "clock",
                    "Clock",
                    "How prayer times are written",
                    ("clock", BLUE),
                    &["12-hour", "24-hour"],
                    usize::from(s.clock24),
                ),
                self.dropdown(
                    "names",
                    "Prayer names",
                    "English or Arabic",
                    ("translate", GREEN),
                    &["English", "العربية"],
                    usize::from(s.names == "ar"),
                ),
                switch(
                    "set:seconds",
                    s.seconds,
                    "Live seconds in countdown",
                    "Counts down to the second",
                    "timer",
                    BLUE,
                ),
                switch(
                    "set:show_sunrise",
                    s.show_sunrise,
                    "Show sunrise time",
                    "When the Fajr time ends",
                    "sun-dim",
                    GOLD,
                ),
                switch(
                    "set:taskbar",
                    s.taskbar,
                    "Show on Fenn's taskbar",
                    "Countdown on the bar, schedule on click",
                    "clock-countdown",
                    TEAL,
                ),
                switch(
                    "set:notch",
                    s.notch,
                    "Next prayer on the notch",
                    "The name and countdown ring in the top pill",
                    "moon-stars",
                    VIOLET,
                ),
                switch(
                    "set:notch_pulse",
                    s.notch_pulse,
                    "Pulse at prayer time",
                    "The top pill pulses when a prayer begins",
                    "bell-simple-ringing",
                    ORANGE,
                ),
                note(
                    "Colours follow Fenn's theme and accent colour automatically.",
                    "dim",
                ),
            ],
        );
        let count =
            s.adjust.values().filter(|v| **v != 0).count() + usize::from(s.hijri_adjust != 0);
        let adjustment = if count == 0 {
            "All as calculated".into()
        } else {
            format!("{count} adjusted")
        };
        let calc = group(
            section("Prayer calculation", "calculator", TEAL, vec![]),
            vec![
                self.dropdown(
                    "school",
                    "Asr time",
                    "Hanafi starts Asr later",
                    ("cloud-sun", TEAL),
                    &["Standard", "Hanafi"],
                    s.school as usize,
                ),
                setting(
                    "Method",
                    times::method(s.method).1,
                    button("set:method", "Change", "list", false, false),
                    "calculator",
                    VIOLET,
                ),
                setting(
                    "Time adjustments",
                    &adjustment,
                    button("set:adjust", "Adjust", "sliders-horizontal", false, false),
                    "sliders-horizontal",
                    BLUE,
                ),
            ],
        );
        let mut reminders = vec![switch(
            "set:alerts",
            s.alerts,
            "Prayer reminders",
            "Shown on Fenn's notch",
            "bell-simple-ringing",
            ORANGE,
        )];
        if s.alerts {
            reminders.extend([
                self.dropdown(
                    "remind",
                    "Remind me before",
                    "Before each prayer begins",
                    ("hourglass-medium", GOLD),
                    &["Off", "5 min", "10 min", "15 min", "30 min"],
                    REMIND.iter().position(|x| *x == s.remind).unwrap_or(0),
                ),
                switch(
                    "set:at_time",
                    s.at_time,
                    "Alert when a prayer time begins",
                    "At the start of each prayer",
                    "alarm",
                    ROSE,
                ),
                switch(
                    "set:open_on_alert",
                    s.open_on_alert,
                    "Open Fenn at prayer time",
                    "Shows this page when the time begins",
                    "eye",
                    BLUE,
                ),
            ]);
        }
        let remind = group(section("Reminders", "alarm", ORANGE, vec![]), reminders);
        let location = group(
            section("Location", "map-pin", ROSE, vec![]),
            vec![
                switch(
                    "set:auto",
                    s.auto,
                    "Automatic location",
                    "Approximate, from your connection",
                    "crosshair",
                    TEAL,
                ),
                setting(
                    "Current city",
                    &self.place().map_or_else(|| "Not set".into(), |p| p.label()),
                    button("nav:location", "Choose city", "map-trifold", false, false),
                    "map-pin",
                    ROSE,
                ),
            ],
        );
        let data = group(
            section("Your data", "folder-open", GOLD, vec![]),
            vec![
                note(
                    "Settings and saved places are kept on this computer, including across updates.",
                    "dim",
                ),
                setting(
                    "Data folder",
                    "plugin-data\\prayer-enhanced",
                    button("data:open", "Open folder", "folder-open", false, false),
                    "folder-open",
                    GOLD,
                ),
            ],
        );
        page(
            "pg:settings",
            self.sky_banner(
                m,
                "Settings",
                "Display, calculation, reminders and location",
                vec![],
            ),
            vec![display, calc, remind, location, data],
        )
    }
    pub(crate) fn draw(&mut self, m: &Model) {
        self.send("tile", json!({"type":"tile","view":self.tile_view(m)}));
        let badge = if self.settings.notch_pulse && self.pulse.is_some_and(|p| p > Instant::now()) {
            json!({"kind":"pulse"})
        } else if self.settings.notch
            && let Some(n) = m.next
        {
            json!({"kind":"ring","progress":(m.progress*1000.).round()/1000.,"label":self.name(n.name,n.at.div_euclid(DAY))})
        } else {
            Value::Null
        };
        self.send("badge", json!({"type":"badge","badge":badge}));
        self.send(
            "active",
            json!({"type":"active","active":self.alert.is_some()}),
        );
        self.send("bar", self.bar_view(m));
        if self.settings.taskbar {
            if self.preview || !self.sent.contains_key("preview") {
                self.send(
                    "preview",
                    json!({"type":"preview","view":self.preview_view(m)}),
                );
            }
            if self.popup || !self.sent.contains_key("popup") {
                self.send(
                    "popup",
                    json!({"type":"popup","view":self.popup_view(m),"title":"Prayer times"}),
                );
            }
        }
        if self.page_open || !self.sent.contains_key("page") {
            let view = match self.screen {
                "location" => self.location(m),
                "settings" => self.settings_view(m),
                _ => self.dashboard(m),
            };
            self.send("page",json!({"type":"page","view":view,"actions":[
                {"id":"nav:settings","icon":"gear","tooltip":"Settings"},{"id":"nav:location","icon":"map-pin","tooltip":"Location"},
                {"id":"nav:home","icon":"house","tooltip":"Today"}]}));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn card_wraps_rows_beneath_heading_to_keep_controls_aligned() {
        let info = line(vec![strong("Heading")], vec![], 8);
        let control = line(vec![cap("Setting")], vec![toggle("setting", true)], 8);
        let view = card(vec![info, control], 8, 12);
        assert_eq!(view["children"][1]["type"], "column");
        assert_eq!(view["children"][1]["children"][0]["type"], "row");
    }

    #[test]
    fn alert_puts_wrapping_details_above_its_button() {
        let view = banner(
            "It's time for Fajr",
            "The prayer time began at 5:21 AM.",
            button("alert:dismiss", "Dismiss", "check", false, false),
            ("alarm", GREEN),
        );
        assert_eq!(view["children"][1]["wrap"], true);
        assert_eq!(view["children"][2]["children"][0]["id"], "alert:dismiss");
    }
}
