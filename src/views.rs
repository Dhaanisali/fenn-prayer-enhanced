use crate::{
    App, Model, REMIND,
    times::{self, DAY, PRAYERS},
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
fn setting(name: &str, detail: &str, control: Value, glyph: &str, color: &str) -> Value {
    let mut v = vec![text(name, "body", "text", false)];
    if !detail.is_empty() {
        v.push(cap(detail));
    }
    line(
        vec![badge(glyph, color, 26), column(v, 0)],
        vec![control],
        8,
    )
}
fn meter(frac: f64, color: &str) -> Value {
    json!({"type":"progress","value":frac,"color":color})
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
    fn header(&self, title: &str, subtitle: &str, glyph: &str, tone: &str, action: Value) -> Value {
        line(
            vec![
                badge(glyph, tone, 38),
                column(vec![text(title, "title", "text", true), cap(subtitle)], 0),
            ],
            vec![action],
            10,
        )
    }
    fn next_card(&self, m: &Model, popup: bool) -> Value {
        let Some(n) = m.next else {
            return banner(
                "Prayer times unavailable here today",
                "Try another calculation method in Settings.",
                Value::Null,
                ("warning", ORANGE),
            );
        };
        let day = n.at.div_euclid(DAY);
        let tomorrow = day != m.day;
        let (_, _, color) = style(n.name);
        let name = self.name(n.name, day);
        let time = self.clock(Some(n.at));
        let label = format!("{time}{}", if tomorrow { " · tomorrow" } else { "" });
        let left = times::countdown(n.at - m.now, self.settings.seconds);
        let mut count = column(vec![cap("Starts in"), mono(left, "title", color, true)], 0);
        count["align"] = "end".into();
        let mut name_nodes = vec![];
        if popup {
            name_nodes.push(text("Next prayer", "small", color, true));
        }
        name_nodes.push(text(
            name,
            if popup { "title" } else { "big" },
            "text",
            true,
        ));
        name_nodes.push(text(
            if popup {
                label
            } else {
                format!("Begins at {label}")
            },
            "small",
            "text",
            false,
        ));
        let mut nodes = vec![];
        if !popup {
            nodes.push(line(
                vec![
                    prayer_badge(n.name, 26, false),
                    text("NEXT PRAYER", "small", color, true),
                ],
                vec![cap(if tomorrow { "Tomorrow" } else { "Today" })],
                8,
            ));
        }
        nodes.push(line(
            vec![
                ring(
                    m.progress,
                    format!("{}%", (m.progress * 100.).round_ties_even()),
                    if popup { 54 } else { 62 },
                    color,
                ),
                column(name_nodes, if popup { 0 } else { 2 }),
            ],
            vec![count],
            if popup { 12 } else { 14 },
        ));
        nodes.push(meter(m.progress, color));
        if !popup {
            let prev = PRAYERS
                .into_iter()
                .find(|p| m.today.get(p) == Some(&n.start))
                .unwrap_or("Isha");
            nodes.push(line(
                vec![
                    icon("clock", 12, "dim"),
                    cap(self.name(prev, m.day)),
                    cap(self.clock(Some(n.start))),
                ],
                vec![
                    text(name, "small", color, true),
                    text(time, "small", color, true),
                ],
                4,
            ));
        }
        card(nodes, 10, if popup { 12 } else { 14 })
    }
    fn prayer_rows(&self, m: &Model, popup: bool) -> Vec<Value> {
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
                if popup {
                    "Now".into()
                } else {
                    end.map_or_else(
                        || "Now".into(),
                        |t| format!("Now · until {}", self.clock(Some(t))),
                    )
                }
            } else if next {
                format!(
                    "{}in {}",
                    if popup { "" } else { "Up next · " },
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
            if popup && highlight {
                right.push(text(&status, "small", tone, true));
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
                !popup || highlight,
            );
            let label = if popup {
                label
            } else {
                column(vec![label, text(status, "small", tone, highlight)], 0)
            };
            let row = line(
                vec![
                    prayer_badge(
                        p,
                        if popup {
                            26
                        } else if highlight {
                            34
                        } else {
                            30
                        },
                        passed,
                    ),
                    label,
                ],
                right,
                10,
            );
            rows.push(if !popup && highlight {
                card(vec![row], 8, 8)
            } else {
                row
            });
            if p == "Fajr"
                && self.settings.show_sunrise
                && let Some(&at) = m.today.get("Sunrise")
            {
                let mut left = vec![
                    badge("sun-dim", GOLD, if popup { 20 } else { 22 }),
                    cap(self.name("Sunrise", m.day)),
                ];
                if !popup {
                    left.push(cap("· Fajr time ends"));
                }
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
        let mut blocks = vec![grid(vec![where_, date], 2)];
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
            blocks.push(self.next_card(m, false));
        }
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
                        .chain(self.prayer_rows(m, false))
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
            self.header(
                greeting,
                "Assalamu alaikum",
                "moon-stars",
                &self.accent,
                Value::Null,
            ),
            blocks,
        )
    }
    fn tile_view(&self, m: &Model) -> Value {
        let mut tile = if let Some(n) = m.next {
            let day = n.at.div_euclid(DAY);
            let (i, _, color) = style(n.name);
            let name = self.name(n.name, day);
            let time = self.clock(Some(n.at));
            let left = times::countdown(n.at - m.now, false);
            let tip = format!("{} at {time} · in {left}", times::name(n.name, false, day));
            let mut v = match self.tile.as_str() {
                "small" => {
                    let label: String = times::name(n.name, false, day).chars().take(3).collect();
                    let mut v = column(vec![ring(m.progress, label, 36, color)], 2);
                    v["align"] = "center".into();
                    v
                }
                "large" => column(
                    vec![
                        line(
                            vec![prayer_badge(n.name, 22, false), cap("Next")],
                            vec![],
                            6,
                        ),
                        text(name, "title", "text", true),
                        mono(time, "body", color, true),
                        cap(format!("in {left}")),
                        meter(m.progress, color),
                    ],
                    2,
                ),
                _ => column(
                    vec![
                        line(
                            vec![icon(i, 13, color), text(name, "small", "text", true)],
                            vec![mono(time, "small", color, true)],
                            4,
                        ),
                        line(vec![cap(format!("in {left}"))], vec![], 8),
                    ],
                    2,
                ),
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
        tile["justify"] = "center".into();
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
                    json!({"text":left,"icon":style(n.name).0,"sub":format!("{name} {time}"),"color":"accent","ring":(m.progress*1000.).round()/1000.}),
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
        let view = if let Some(n) = m.next {
            let day = n.at.div_euclid(DAY);
            let color = style(n.name).2;
            let left = times::countdown(n.at - m.now, false);
            column(
                vec![
                    line(
                        vec![
                            prayer_badge(n.name, 22, false),
                            text("NEXT PRAYER", "small", color, true),
                        ],
                        vec![cap(if day == m.day { "Today" } else { "Tomorrow" })],
                        6,
                    ),
                    line(
                        vec![text(self.name(n.name, day), "big", "text", true)],
                        vec![mono(self.clock(Some(n.at)), "title", color, true)],
                        8,
                    ),
                    meter(m.progress, color),
                    line(
                        vec![text(format!("Starts in {left}"), "small", "text", false)],
                        vec![cap(self.place().map_or("", |p| p.name.as_str()))],
                        8,
                    ),
                ],
                6,
            )
        } else {
            column(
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
            )
        };
        column(vec![view, json!({"type":"spacer","size":40})], 0)
    }
    fn popup_view(&self, m: &Model) -> Value {
        if m.next.is_none() {
            return column(
                vec![
                    note("Choose your city to see today's prayer times.", "dim"),
                    button("bar:location", "Choose city", "map-trifold", true, true),
                ],
                10,
            );
        }
        let mut nodes = vec![];
        if let Some((n, _)) = self.alert {
            nodes.push(banner(
                &format!("It's time for {}", times::name(n, false, m.day)),
                "",
                button("alert:dismiss", "Dismiss", "check", false, false),
                ("alarm", GREEN),
            ));
        }
        nodes.extend([
            self.next_card(m, true),
            card(self.prayer_rows(m, true), 8, 12),
            line(
                vec![
                    icon("map-pin", 14, "pink"),
                    cap(self.place().map_or("", |p| p.name.as_str())),
                ],
                vec![icon("calendar-blank", 14, "green"), cap(self.hijri(m.day))],
                6,
            ),
            button("bar:open", "Open full page", "house", false, true),
        ]);
        column(nodes, 10)
    }
    fn location(&self, m: &Model) -> Value {
        let s = &self.settings;
        let active = if let Some(p) = self.place() {
            let (mode, color, description) = if self.actual_auto() {
                (
                    "Automatic",
                    "teal",
                    "Approximate location from your internet connection.",
                )
            } else if s.auto {
                (
                    "Saved city",
                    "orange",
                    "Automatic location isn't available yet, so your saved city is used.",
                )
            } else {
                ("Selected", "green", "You chose this city.")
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
            card(
                vec![
                    line(
                        vec![
                            badge("map-pin", ROSE, 42),
                            column(vec![text(&p.name, "title", "text", true), cap(subtitle)], 0),
                        ],
                        vec![text(mode, "small", color, true)],
                        10,
                    ),
                    note(
                        format!(
                            "{description} Times use {zone} (UTC{sign}{:02}:{:02}) · {:.2}, {:.2}",
                            off / 3600,
                            off % 3600 / 60,
                            p.lat,
                            p.lon
                        ),
                        "dim",
                    ),
                ],
                8,
                12,
            )
        } else {
            banner(
                "No location selected",
                "Search for your city below, or turn on automatic location.",
                Value::Null,
                ("map-pin-line", ORANGE),
            )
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
        let mut saved = vec![
            section(
                "Saved places",
                "bookmark-simple",
                GOLD,
                vec![cap(format!("{}/8", s.places.len()))],
            ),
            note(
                if s.places.is_empty() {
                    "Cities you choose are kept here so you can switch quickly."
                } else {
                    "Choose Use to switch city."
                },
                "dim",
            ),
        ];
        for (i, p) in s.places.iter().enumerate() {
            let selected = !self.actual_auto() && self.place().is_some_and(|x| x.same(p));
            saved.push(line(
                vec![
                    badge("map-pin", if selected { GREEN } else { GREY }, 28),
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
            ));
        }
        let subtitle = self.place().map_or_else(
            || "Choose where you pray".into(),
            |p| format!("Prayer times for {}", p.name),
        );
        page(
            "pg:location",
            self.header("Location", &subtitle, "map-pin", ROSE, Value::Null),
            vec![
                active,
                card(auto, 8, 12),
                card(search, 8, 12),
                card(saved, 8, 12),
            ],
        )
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
                self.header(
                    "Calculation method",
                    "Choose the convention used where you live",
                    "calculator",
                    TEAL,
                    button("sub:back", "Back", "arrow-left", false, false),
                ),
                vec![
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
                    vec![badge(glyph, tone, 26), text(name, "body", "text", false)],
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
            let mut rows = vec![
                section("Prayer times", "clock", BLUE, vec![]),
                note("Minutes added to the calculated times (up to ±30).", "dim"),
            ];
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
            let hijri = card(
                vec![
                    section("Hijri date", "calendar-blank", GREEN, vec![]),
                    note(
                        format!(
                            "Use this if your local moon sighting differs. Today: {}",
                            self.hijri(m.day)
                        ),
                        "dim",
                    ),
                    row("hijri", "Day offset", s.hijri_adjust, "day", "moon", GREEN),
                ],
                8,
                12,
            );
            return page(
                "pg:settings:adjust",
                self.header(
                    "Fine-tune times",
                    "Match your local mosque timetable",
                    "sliders-horizontal",
                    BLUE,
                    button("sub:back", "Back", "arrow-left", false, false),
                ),
                vec![
                    card(rows, 8, 12),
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
        let display = card(
            vec![
                section("Display", "eye", BLUE, vec![]),
                column(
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
                    ],
                    10,
                ),
                switch(
                    "set:seconds",
                    s.seconds,
                    "Live seconds in countdown",
                    "",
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
            10,
            12,
        );
        let count =
            s.adjust.values().filter(|v| **v != 0).count() + usize::from(s.hijri_adjust != 0);
        let adjustment = if count == 0 {
            "All as calculated".into()
        } else {
            format!("{count} adjusted")
        };
        let calc = card(
            vec![
                section("Prayer calculation", "calculator", TEAL, vec![]),
                note("How prayer times are worked out for your city.", "dim"),
                column(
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
                    10,
                ),
            ],
            10,
            12,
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
                    "",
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
        let remind = card(
            vec![
                section("Reminders", "alarm", ORANGE, vec![]),
                column(
                    std::iter::once(json!({"type":"divider"}))
                        .chain(reminders)
                        .collect(),
                    10,
                ),
            ],
            10,
            12,
        );
        let location = card(
            vec![
                section("Location", "map-pin", ROSE, vec![]),
                column(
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
                    10,
                ),
            ],
            10,
            12,
        );
        let data = card(
            vec![
                section("Your data", "folder-open", GOLD, vec![]),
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
            8,
            12,
        );
        page(
            "pg:settings",
            self.header(
                "Settings",
                "Display, calculation, reminders and location",
                "gear",
                VIOLET,
                Value::Null,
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
