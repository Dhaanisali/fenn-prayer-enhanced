#![windows_subsystem = "windows"]

mod http;
mod scene;
mod times;
mod views;

use chrono::{Local, Offset, Utc};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, HashMap, HashSet},
    env, fs,
    io::{self, BufRead, Write},
    path::{Path, PathBuf},
    sync::mpsc::{self, RecvTimeoutError, Sender},
    thread,
    time::{Duration, Instant},
};
use times::{DAY, Next, PRAYERS, Times};

#[derive(Clone, Default, Serialize, Deserialize)]
#[serde(default)]
struct Place {
    name: String,
    region: String,
    country: String,
    cc: String,
    lat: f64,
    lon: f64,
    tz: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    offset: Option<i64>,
    #[serde(skip_serializing_if = "String::is_empty")]
    offset_day: String,
}
impl Place {
    fn same(&self, p: &Self) -> bool {
        (self.lat - p.lat).abs() < 0.01 && (self.lon - p.lon).abs() < 0.01
    }
    fn valid(&self) -> bool {
        (-90.0..=90.).contains(&self.lat)
            && (-180.0..=180.).contains(&self.lon)
            && !self.name.is_empty()
    }
    fn label(&self) -> String {
        let mut parts = vec![];
        for v in [&self.name, &self.region, &self.country] {
            if !v.is_empty() && !parts.contains(&v) {
                parts.push(v);
            }
        }
        parts
            .iter()
            .map(|v| v.as_str())
            .collect::<Vec<_>>()
            .join(", ")
    }
}
const REMIND: [i64; 5] = [0, 5, 10, 15, 30];
#[derive(Serialize, Deserialize)]
#[serde(default)]
struct Settings {
    version: u8,
    auto: bool,
    auto_place: Option<Place>,
    place: Option<Place>,
    places: Vec<Place>,
    method: i64,
    school: i64,
    adjust: BTreeMap<String, i64>,
    hijri_adjust: i64,
    clock24: bool,
    names: String,
    show_sunrise: bool,
    seconds: bool,
    alerts: bool,
    remind: i64,
    at_time: bool,
    open_on_alert: bool,
    taskbar: bool,
    notch: bool,
    notch_pulse: bool,
}
impl Default for Settings {
    fn default() -> Self {
        Self {
            version: 3,
            auto: true,
            auto_place: None,
            place: None,
            places: vec![],
            method: 3,
            school: 0,
            adjust: PRAYERS.map(|n| (n.to_owned(), 0)).into(),
            hijri_adjust: 0,
            clock24: false,
            names: "en".into(),
            show_sunrise: true,
            seconds: true,
            alerts: true,
            remind: 10,
            at_time: true,
            open_on_alert: false,
            taskbar: true,
            notch: true,
            notch_pulse: true,
        }
    }
}
impl Settings {
    fn clean(mut self) -> Self {
        self.method = times::method(self.method).0;
        self.school = i64::from(self.school == 1);
        self.hijri_adjust = self.hijri_adjust.clamp(-2, 2);
        self.adjust.retain(|key, v| {
            *v = (*v).clamp(-30, 30);
            PRAYERS.contains(&key.as_str())
        });
        for n in PRAYERS {
            self.adjust.entry(n.into()).or_default();
        }
        self.place = self.place.filter(Place::valid);
        self.auto_place = self.auto_place.filter(Place::valid);
        self.places.retain(Place::valid);
        self.places.truncate(8);
        if !REMIND.contains(&self.remind) {
            self.remind = 10;
        }
        self
    }
}
#[derive(Default, Serialize, Deserialize)]
#[serde(default)]
struct Cache {
    ip_at: f64,
    hijri: BTreeMap<String, [i64; 3]>,
}
fn load<T: Default + for<'a> Deserialize<'a> + Serialize>(dir: &Path, name: &str) -> T {
    let name = format!("{name}.json");
    let raw = fs::read(dir.join(&name)).or_else(|e| {
        if e.kind() == io::ErrorKind::NotFound {
            dir.parent()
                .map_or(Err(e), |parent| fs::read(parent.join("prayer").join(&name)))
        } else {
            Err(e)
        }
    });
    let Ok(raw) = raw else {
        return T::default();
    };
    if let Ok(value) = serde_json::from_slice(&raw) {
        return value;
    }
    let Ok(Value::Object(fields)) = serde_json::from_slice(&raw) else {
        return T::default();
    };
    let Ok(mut result) = serde_json::to_value(T::default()) else {
        return T::default();
    };
    for (k, v) in fields {
        if let Some(old) = result.get_mut(&k) {
            let old = std::mem::replace(old, v);
            if serde_json::from_value::<T>(result.clone()).is_err() {
                result[&k] = old;
            }
        }
    }
    serde_json::from_value(result).unwrap_or_default()
}
fn save(dir: &Path, name: &str, data: &impl Serialize) -> io::Result<()> {
    fs::create_dir_all(dir)?;
    let pending = dir.join(format!("{name}.json.tmp"));
    fs::write(&pending, serde_json::to_vec_pretty(data)?)?;
    fs::rename(pending, dir.join(format!("{name}.json")))
}
#[derive(Clone)]
enum Job {
    Search(u64, String),
    Ip,
    Offset(Place, String),
    Hijri(i64),
}
impl Job {
    fn key(&self) -> &'static str {
        match self {
            Self::Search(..) => "search",
            Self::Ip => "ip",
            Self::Offset(..) => "offset",
            Self::Hijri(..) => "hijri",
        }
    }
}
enum Reply {
    Places(Vec<Place>),
    Place(Place),
    Offset(i64),
    Hijri([i64; 3]),
}
enum Message {
    Host(Value),
    Result(Box<(Job, Result<Reply, String>)>),
    Exit,
}
fn string(v: &Value, key: &str) -> String {
    v[key]
        .as_str()
        .unwrap_or("")
        .trim()
        .chars()
        .take(80)
        .collect()
}
fn number(v: &Value) -> Option<f64> {
    v.as_f64().or_else(|| v.as_str()?.parse().ok())
}
fn get(host: &str, path: &str) -> Result<Value, String> {
    let (status, bytes) = http::get(host, path)
        .map_err(|_| "No internet connection, or the service is unreachable.".to_owned())?;
    if status != 200 {
        return Err(format!(
            "The service answered with an error ({status}). Try again later."
        ));
    }
    serde_json::from_slice(&bytes).map_err(|_| "The service sent an unexpected response.".into())
}
fn encode(input: &str) -> String {
    input
        .bytes()
        .map(|b| {
            if b.is_ascii_alphanumeric() || b"-_.~".contains(&b) {
                char::from(b).to_string()
            } else {
                format!("%{b:02X}")
            }
        })
        .collect()
}
fn place(v: &Value, ip: bool) -> Option<Place> {
    let mut name = string(v, if ip { "city" } else { "name" });
    let region = string(v, if ip { "region" } else { "admin1" });
    if name.is_empty() && ip {
        name = if region.is_empty() {
            "Approximate location".into()
        } else {
            region.clone()
        };
    }
    let p = Place {
        name,
        region,
        country: string(v, "country"),
        cc: string(v, "country_code"),
        lat: (number(&v["latitude"])? * 10000.).round() / 10000.,
        lon: (number(&v["longitude"])? * 10000.).round() / 10000.,
        tz: string(v, "timezone"),
        ..Place::default()
    };
    p.valid().then_some(p)
}
fn work(job: &Job) -> Result<Reply, String> {
    match job {
        Job::Search(_, q) => {
            let v = get(
                "geocoding-api.open-meteo.com",
                &format!(
                    "/v1/search?name={}&count=8&language=en&format=json",
                    encode(q)
                ),
            )?;
            Ok(Reply::Places(
                v["results"]
                    .as_array()
                    .into_iter()
                    .flatten()
                    .filter_map(|v| place(v, false))
                    .take(8)
                    .collect(),
            ))
        }
        Job::Ip => place(&get("get.geojs.io", "/v1/ip/geo.json")?, true)
            .map(Reply::Place)
            .ok_or("Automatic location is unavailable. Search for your city instead.".into()),
        Job::Offset(p, _) => {
            let v = get(
                "api.open-meteo.com",
                &format!(
                    "/v1/forecast?latitude={}&longitude={}&timezone=auto&forecast_days=1&current=is_day",
                    p.lat, p.lon
                ),
            )?;
            v["utc_offset_seconds"]
                .as_i64()
                .filter(|n| n.abs() <= 50400)
                .map(Reply::Offset)
                .ok_or("Could not determine the city's time zone.".into())
        }
        Job::Hijri(day) => {
            let (y, m, d) = times::date(*day);
            let v = get("api.aladhan.com", &format!("/v1/gToH/{d:02}-{m:02}-{y:04}"))?;
            let h = &v["data"]["hijri"];
            let value = |v: &Value| v.as_i64().or_else(|| v.as_str()?.parse().ok());
            match (
                value(&h["year"]),
                value(&h["month"]["number"]),
                value(&h["day"]),
            ) {
                (Some(y), Some(m @ 1..=12), Some(d @ 1..=30)) => Ok(Reply::Hijri([y, m, d])),
                _ => Err("Hijri date unavailable.".into()),
            }
        }
    }
}
struct Model {
    now: i64,
    day: i64,
    today: Times,
    next: Option<Next>,
    current: Option<&'static str>,
    progress: f64,
    offset: i64,
    guess: bool,
}
struct Schedule {
    key: (i64, i64),
    today: Times,
    tomorrow: Times,
    yesterday: Times,
}
struct App {
    settings: Settings,
    cache: Cache,
    dir: Option<PathBuf>,
    tx: Sender<Message>,
    pending: HashSet<&'static str>,
    attempted: HashMap<&'static str, Instant>,
    errors: HashMap<&'static str, String>,
    sent: HashMap<&'static str, Value>,
    screen: &'static str,
    sub: &'static str,
    dropdown: String,
    page_open: bool,
    taskbar: bool,
    preview: bool,
    popup: bool,
    tile: String,
    tile_size: (f64, f64),
    width: u64,
    accent: String,
    query: String,
    results: Option<Vec<Place>>,
    query_token: u64,
    search_due: Option<Instant>,
    search_active: Option<u64>,
    notice: Option<(String, String, Instant)>,
    alert: Option<(&'static str, Instant)>,
    pulse: Option<Instant>,
    fired: HashSet<(i64, &'static str, i64)>,
    schedule: Option<Schedule>,
    last: Option<Instant>,
}
impl App {
    fn new(tx: Sender<Message>) -> Self {
        let dir = env::var_os("FENN_DATA_DIR").map(PathBuf::from);
        let settings = dir
            .as_deref()
            .map_or_else(Settings::default, |d| load::<Settings>(d, "settings"))
            .clean();
        let cache = dir
            .as_deref()
            .map_or_else(Cache::default, |d| load(d, "cache"));
        Self {
            settings,
            cache,
            dir,
            tx,
            pending: HashSet::new(),
            attempted: HashMap::new(),
            errors: HashMap::new(),
            sent: HashMap::new(),
            screen: "home",
            sub: "",
            dropdown: String::new(),
            page_open: false,
            taskbar: false,
            preview: false,
            popup: false,
            tile: "wide".into(),
            tile_size: (104., 36.),
            width: 536,
            accent: "#7C5CFF".into(),
            query: String::new(),
            results: None,
            query_token: 0,
            search_due: None,
            search_active: None,
            notice: None,
            alert: None,
            pulse: None,
            fired: HashSet::new(),
            schedule: None,
            last: None,
        }
    }
    fn save(&self) {
        if let Some(dir) = &self.dir
            && let Err(e) = save(dir, "settings", &self.settings)
        {
            eprintln!("Prayer Companion: {e}");
        }
    }
    fn save_cache(&self) {
        if let Some(dir) = &self.dir
            && let Err(e) = save(dir, "cache", &self.cache)
        {
            eprintln!("Prayer Companion: {e}");
        }
    }
    fn place(&self) -> Option<&Place> {
        let s = &self.settings;
        if s.auto {
            s.auto_place.as_ref().or(s.place.as_ref())
        } else {
            s.place.as_ref().or(s.auto_place.as_ref())
        }
    }
    fn actual_auto(&self) -> bool {
        self.settings.auto && self.settings.auto_place.is_some()
    }
    fn model(&mut self) -> Model {
        let utc = Utc::now();
        let local = i64::from(Local::now().offset().local_minus_utc());
        let mut guess = false;
        let offset = self
            .place()
            .filter(|_| !self.actual_auto())
            .map_or(local, |p| {
                if let Ok(tz) = p.tz.parse::<chrono_tz::Tz>() {
                    return i64::from(utc.with_timezone(&tz).offset().fix().local_minus_utc());
                }
                p.offset.filter(|n| n.abs() <= 50400).unwrap_or_else(|| {
                    guess = true;
                    local
                })
            });
        let now = utc.timestamp() + offset;
        let day = now.div_euclid(DAY);
        if self
            .schedule
            .as_ref()
            .is_none_or(|s| s.key != (day, offset))
        {
            let times = |d| {
                self.place().map_or_else(Times::new, |p| {
                    times::calculate(
                        d,
                        p.lat,
                        p.lon,
                        offset,
                        self.settings.method,
                        self.settings.school,
                        &self.settings.adjust,
                    )
                })
            };
            self.schedule = Some(Schedule {
                key: (day, offset),
                today: times(day),
                tomorrow: times(day + 1),
                yesterday: times(day - 1),
            });
        }
        let s = self.schedule.as_ref().expect("schedule initialized above");
        let next = times::next(now, &s.today, &s.tomorrow, &s.yesterday);
        Model {
            now,
            day,
            today: s.today.clone(),
            next,
            current: times::current(now, &s.today),
            progress: next.map_or(0., |n| times::progress(now, n)),
            offset,
            guess,
        }
    }
    fn navigate(&mut self, page: &str) {
        self.screen = match page {
            "location" => "location",
            "settings" => "settings",
            _ => "home",
        };
        self.sub = "";
        self.dropdown.clear();
    }
    fn remember(&mut self, p: Place) {
        self.settings.places.retain(|v| !v.same(&p));
        self.settings.places.insert(0, p);
        self.settings.places.truncate(8);
    }
    fn select(&mut self, p: Place) {
        self.settings.auto = false;
        self.settings.place = Some(p.clone());
        self.remember(p);
        self.schedule = None;
        self.save();
    }
    fn enqueue(&mut self, job: Job, force: bool) {
        let name = job.key();
        if self.pending.contains(name)
            || (!force
                && self
                    .attempted
                    .get(name)
                    .is_some_and(|t| t.elapsed() < Duration::from_secs(300)))
        {
            return;
        }
        self.pending.insert(name);
        self.attempted.insert(name, Instant::now());
        let tx = self.tx.clone();
        thread::spawn(move || {
            let result = work(&job);
            let _ = tx.send(Message::Result(Box::new((job, result))));
        });
    }
    fn maintain(&mut self, m: &Model, force: bool) {
        if self.settings.auto
            && (force
                || self.settings.auto_place.is_none()
                || Utc::now().timestamp() as f64 - self.cache.ip_at > 21600.)
        {
            self.enqueue(Job::Ip, force);
        }
        let today = times::iso(m.day);
        if let Some(p) = self
            .place()
            .filter(|p| {
                !self.actual_auto()
                    && p.tz.parse::<chrono_tz::Tz>().is_err()
                    && p.offset_day != today
            })
            .cloned()
        {
            self.enqueue(Job::Offset(p, today), force);
        }
        let h = m.day + self.settings.hijri_adjust;
        if !self.cache.hijri.contains_key(&times::iso(h)) {
            self.enqueue(Job::Hijri(h), force);
        }
        if self.search_due.is_some_and(|t| Instant::now() >= t) && !self.pending.contains("search")
        {
            self.search_due = None;
            self.search_active = Some(self.query_token);
            self.enqueue(Job::Search(self.query_token, self.query.clone()), true);
        }
    }
    fn on_result(&mut self, job: Job, result: Result<Reply, String>) {
        let key = job.key();
        self.pending.remove(key);
        if let Job::Search(token, _) = &job {
            self.search_active = None;
            if *token != self.query_token {
                return;
            }
        }
        let reply = match result {
            Ok(reply) => {
                self.errors.remove(key);
                reply
            }
            Err(e) => {
                self.errors.insert(key, e);
                return;
            }
        };
        match (job, reply) {
            (Job::Ip, Reply::Place(p)) => {
                self.settings.auto_place = Some(p);
                self.cache.ip_at = Utc::now().timestamp() as f64;
                self.schedule = None;
                self.save();
                self.save_cache();
            }
            (Job::Offset(p, day), Reply::Offset(offset)) => {
                for x in self
                    .settings
                    .place
                    .iter_mut()
                    .chain(self.settings.auto_place.iter_mut())
                    .chain(self.settings.places.iter_mut())
                {
                    if x.same(&p) {
                        x.offset = Some(offset);
                        x.offset_day = day.clone();
                    }
                }
                self.schedule = None;
                self.save();
            }
            (Job::Hijri(day), Reply::Hijri(h)) => {
                self.cache.hijri.insert(times::iso(day), h);
                while self.cache.hijri.len() > 10 {
                    self.cache.hijri.pop_first();
                }
                self.save_cache();
            }
            (Job::Search(..), Reply::Places(places)) => self.results = Some(places),
            _ => {}
        }
    }
    fn check_alerts(&mut self, m: &Model) {
        let now = Instant::now();
        if self.notice.as_ref().is_some_and(|(_, _, end)| now >= *end) {
            self.notice = None;
        }
        if self.alert.is_some_and(|(_, end)| now >= end) {
            self.alert = None;
        }
        self.fired.retain(|(day, _, _)| *day >= m.day - 1);
        if !self.settings.alerts {
            self.alert = None;
            self.pulse = None;
            return;
        }
        if let Some(n) = m.next {
            let s = n.at - m.now;
            let r = self.settings.remind;
            if r > 0
                && s > 0
                && s <= r * 60
                && s > r * 60 - 300
                && self.fired.insert((n.at.div_euclid(DAY), n.name, r))
            {
                self.pulse = Some(now + Duration::from_secs(60));
                self.notice = Some((
                    format!(
                        "{} in {r} minutes",
                        times::name(n.name, false, n.at.div_euclid(DAY)),
                    ),
                    format!("Starts at {}.", self.clock(Some(n.at))),
                    now + Duration::from_secs(60),
                ));
            }
        }
        if self.settings.at_time
            && let Some(n) = m.current
            && let Some(&at) = m.today.get(n)
            && (0..300).contains(&(m.now - at))
            && self.fired.insert((m.day, n, 0))
        {
            self.alert = Some((n, now + Duration::from_secs(1200)));
            self.pulse = Some(now + Duration::from_secs(90));
            if self.settings.open_on_alert {
                emit(&json!({"type":"show"}));
            }
        }
    }
    fn clock(&self, at: Option<i64>) -> String {
        times::clock(at, self.settings.clock24)
    }
    fn name<'a>(&self, n: &'a str, d: i64) -> &'a str {
        times::name(n, self.settings.names == "ar", d)
    }
    fn hijri(&self, d: i64) -> String {
        let d = d + self.settings.hijri_adjust;
        times::hijri(
            self.cache
                .hijri
                .get(&times::iso(d))
                .copied()
                .unwrap_or_else(|| times::tabular(d)),
            false,
        )
    }
    fn clear_search(&mut self) {
        self.query.clear();
        self.results = None;
        self.query_token = self.query_token.wrapping_add(1);
        self.search_due = None;
        self.errors.remove("search");
    }
    fn request_search(&mut self, q: &str) {
        self.clear_search();
        self.query = q.trim().chars().take(120).collect();
        if self.query.chars().count() >= 2 {
            self.search_due = Some(Instant::now());
        }
    }
    fn setting(&mut self, key: &str, index: i64) {
        match key {
            "clock" => self.settings.clock24 = index == 1,
            "names" => self.settings.names = if index == 1 { "ar" } else { "en" }.into(),
            "school" => {
                self.settings.school = i64::from(index == 1);
                self.schedule = None;
            }
            "remind" => {
                if let Some(r) = usize::try_from(index).ok().and_then(|i| REMIND.get(i)) {
                    self.settings.remind = *r;
                }
            }
            _ => return,
        }
        self.save();
    }
    fn action(&mut self, id: &str, value: &Value, kind: &str) {
        let (head, tail) = id.split_once(':').unwrap_or((id, ""));
        match (head, tail) {
            ("nav", page) => self.navigate(page),
            ("bar", "open" | "location" | "settings") => {
                self.navigate(tail);
                emit(&json!({"type":"close_popup"}));
                emit(&json!({"type":"show"}));
            }
            ("bar", "hide") => {
                self.settings.taskbar = false;
                self.popup = false;
                emit(&json!({"type":"close_popup"}));
                self.save();
            }
            ("notice", "close") => self.notice = None,
            ("alert", "dismiss") => self.alert = None,
            ("data", "open") => {
                if let Some(dir) = &self.dir {
                    emit(&json!({"type":"open","target":dir}));
                }
            }
            ("loc", "clear") => self.clear_search(),
            ("loc", "search") if kind == "submit" || kind.is_empty() => {
                self.request_search(value.as_str().unwrap_or(""))
            }
            ("loc", "detect") => {
                self.errors.remove("ip");
                self.enqueue(Job::Ip, true);
            }
            ("loc" | "set", "auto") => {
                if let Some(auto) = value.as_bool() {
                    self.settings.auto = auto;
                    if !auto
                        && self.settings.place.is_none()
                        && let Some(p) = self.settings.auto_place.clone()
                    {
                        self.select(p);
                    }
                    if auto {
                        self.enqueue(Job::Ip, true);
                    }
                    self.schedule = None;
                    self.save();
                }
            }
            ("res" | "saved", i) => {
                if let Ok(i) = i.parse::<usize>() {
                    let p = if head == "res" {
                        self.results.as_ref().and_then(|r| r.get(i))
                    } else {
                        self.settings.places.get(i)
                    }
                    .cloned();
                    if let Some(p) = p {
                        self.select(p.clone());
                        if head == "res" {
                            self.clear_search();
                            self.navigate("home");
                            self.notice = Some((
                                format!("Location set to {}", p.name),
                                "Prayer times updated.".into(),
                                Instant::now() + Duration::from_secs(6),
                            ));
                        }
                    }
                }
            }
            ("forget", i) => {
                if let Ok(i) = i.parse::<usize>()
                    && i < self.settings.places.len()
                {
                    let p = self.settings.places.remove(i);
                    if !self.settings.auto
                        && self.settings.place.as_ref().is_some_and(|x| x.same(&p))
                    {
                        self.settings.place = self.settings.places.first().cloned();
                        self.settings.auto = self.settings.place.is_none();
                        self.schedule = None;
                    }
                    self.save();
                }
            }
            ("dd", key) => {
                if self.dropdown == key {
                    self.dropdown.clear();
                } else {
                    self.dropdown = key.into();
                }
            }
            ("pick", data) => {
                if let Some((key, index)) = data.split_once(':')
                    && let Ok(i) = index.parse()
                {
                    self.setting(key, i);
                    self.dropdown.clear();
                }
            }
            ("set", "method") => self.sub = "method",
            ("set", "adjust") => self.sub = "adjust",
            ("sub", "back") => self.sub = "",
            ("method", id) => {
                if let Ok(id) = id.parse::<i64>()
                    && times::METHODS.iter().any(|m| m.0 == id)
                {
                    self.settings.method = id;
                    self.sub = "";
                    self.schedule = None;
                    self.save();
                }
            }
            ("adj", "reset" | "reset:all") => {
                self.settings.adjust.values_mut().for_each(|v| *v = 0);
                self.settings.hijri_adjust = 0;
                self.schedule = None;
                self.save();
            }
            ("adj", data) => {
                if let Some((name, op)) = data.split_once(':') {
                    let delta = if op == "plus" {
                        1
                    } else if op == "minus" {
                        -1
                    } else {
                        return;
                    };
                    if name == "hijri" {
                        self.settings.hijri_adjust =
                            (self.settings.hijri_adjust + delta).clamp(-2, 2);
                        self.attempted.remove("hijri");
                    } else if let Some(adj) = self.settings.adjust.get_mut(name) {
                        *adj = (*adj + delta).clamp(-30, 30);
                        self.schedule = None;
                    }
                    self.save();
                }
            }
            ("set", key) => {
                if let Some(i) = value["index"].as_i64() {
                    self.setting(key, i);
                } else if let Some(v) = value.as_bool() {
                    let field = match key {
                        "alerts" => &mut self.settings.alerts,
                        "at_time" => &mut self.settings.at_time,
                        "open_on_alert" => &mut self.settings.open_on_alert,
                        "seconds" => &mut self.settings.seconds,
                        "show_sunrise" => &mut self.settings.show_sunrise,
                        "taskbar" => &mut self.settings.taskbar,
                        "notch" => &mut self.settings.notch,
                        "notch_pulse" => &mut self.settings.notch_pulse,
                        _ => return,
                    };
                    *field = v;
                    self.save();
                }
            }
            ("retry", _) => {
                self.errors.clear();
                self.attempted.clear();
            }
            _ => {}
        }
    }
    fn host(&mut self, v: &Value) -> bool {
        match v["type"].as_str() {
            Some("shutdown") => return false,
            Some("hello" | "theme") => {
                if let Some(b) = v["taskbar"].as_bool() {
                    self.taskbar = b;
                }
                if let Some(a) = v["accent"]
                    .as_str()
                    .or_else(|| v["theme"]["accent"].as_str())
                    && a.len() == 7
                    && a.starts_with('#')
                    && a.as_bytes()[1..].iter().all(u8::is_ascii_hexdigit)
                {
                    self.accent = a.into();
                }
            }
            Some("page_open") => {
                self.page_open = true;
                self.sent.remove("page");
            }
            Some("page_close") => self.page_open = false,
            Some("popup_open") => self.popup = true,
            Some("popup_close") => self.popup = false,
            Some("preview_open") => self.preview = true,
            Some("preview_close") => self.preview = false,
            Some("taskbar") => self.taskbar = v["on"].as_bool().unwrap_or(false),
            Some("layout") => match v["target"].as_str() {
                Some("tile") => {
                    self.tile = v["size"].as_str().unwrap_or("wide").into();
                    let side = |key: &str, or: f64| {
                        v[key]
                            .as_f64()
                            .filter(|n| (24. ..=600.).contains(n))
                            .unwrap_or(or)
                    };
                    let tall = if self.tile == "large" { 78. } else { 36. };
                    self.tile_size = (side("width", 104.), side("height", tall));
                }
                Some("page") => {
                    self.width = v["width"]
                        .as_f64()
                        .filter(|width| *width > 200.)
                        .map_or(536, |width| width.round() as u64)
                }
                _ => {}
            },
            Some("event") => self.action(
                v["id"].as_str().unwrap_or(""),
                &v["value"],
                v["kind"].as_str().unwrap_or(""),
            ),
            _ => {}
        }
        true
    }
    fn send(&mut self, key: &'static str, frame: Value) {
        if self.sent.get(key) != Some(&frame) {
            emit(&frame);
            self.sent.insert(key, frame);
        }
    }
}
fn emit(frame: &Value) {
    let mut out = io::stdout().lock();
    let _ = writeln!(out, "{frame}");
    let _ = out.flush();
}
fn main() {
    let (tx, rx) = mpsc::channel();
    let mut app = App::new(tx.clone());
    thread::spawn(move || {
        for line in io::stdin().lock().lines().map_while(Result::ok) {
            if let Ok(v) = serde_json::from_str(&line)
                && tx.send(Message::Host(v)).is_err()
            {
                return;
            }
        }
        let _ = tx.send(Message::Exit);
    });
    let mut ready = false;
    loop {
        match rx.recv_timeout(Duration::from_millis(500)) {
            Ok(Message::Host(v)) => {
                ready |= v["type"] == "hello";
                if !app.host(&v) {
                    break;
                }
            }
            Ok(Message::Result(data)) => {
                let (j, r) = *data;
                app.on_result(j, r);
            }
            Ok(Message::Exit) | Err(RecvTimeoutError::Disconnected) => break,
            Err(RecvTimeoutError::Timeout) => {}
        }
        if !ready {
            continue;
        }
        let m = app.model();
        app.maintain(&m, false);
        if app
            .last
            .is_none_or(|t| t.elapsed() >= Duration::from_secs(1))
        {
            app.check_alerts(&m);
            app.last = Some(Instant::now());
        }
        app.draw(&m);
    }
}

#[cfg(test)]
mod app_tests {
    use super::*;

    #[test]
    fn clearing_search_retires_the_old_response() {
        let (tx, _rx) = mpsc::channel();
        let mut app = App::new(tx);
        app.request_search("Kochi");
        let token = app.query_token;
        app.search_active = Some(token);
        app.pending.insert("search");
        app.clear_search();
        assert!(app.query.is_empty());
        assert_ne!(app.search_active, Some(app.query_token));
        app.on_result(Job::Search(token, "Kochi".into()), Err("old error".into()));
        assert!(!app.errors.contains_key("search"));
        assert!(app.results.is_none());
        assert!(app.search_active.is_none());
    }

    #[test]
    fn reopening_invalidates_the_cached_page() {
        let (tx, _rx) = mpsc::channel();
        let mut app = App::new(tx);
        app.sent.insert("page", json!({"type":"page"}));
        assert!(app.host(&json!({"type":"page_open"})));
        assert!(app.page_open);
        assert!(!app.sent.contains_key("page"));
    }
}
