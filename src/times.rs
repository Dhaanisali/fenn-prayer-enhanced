use std::collections::BTreeMap;

pub const DAY: i64 = 86_400;
pub const PRAYERS: [&str; 5] = ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"];
const ALL: [&str; 6] = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"];
pub const METHODS: [(i64, &str, f64, f64, bool); 19] = [
    (3, "Muslim World League", 18., 17., false),
    (2, "ISNA (North America)", 15., 15., false),
    (5, "Egyptian General Authority", 19.5, 17.5, false),
    (4, "Umm Al-Qura, Makkah", 18.5, 90., true),
    (
        1,
        "University of Islamic Sciences, Karachi",
        18.,
        18.,
        false,
    ),
    (13, "Diyanet, Türkiye", 18., 17., false),
    (8, "Gulf Region", 19.5, 90., true),
    (9, "Kuwait", 18., 17.5, false),
    (10, "Qatar", 18., 90., true),
    (11, "Majlis Ugama Islam Singapura", 20., 18., false),
    (17, "JAKIM, Malaysia", 20., 18., false),
    (20, "KEMENAG, Indonesia", 20., 18., false),
    (12, "UOIF, France", 12., 12., false),
    (14, "Spiritual Administration, Russia", 16., 15., false),
    (16, "Dubai", 18.2, 18.2, false),
    (18, "Tunisia", 18., 18., false),
    (19, "Algeria", 18., 17., false),
    (21, "Morocco", 19., 17., false),
    (23, "Jordan", 18., 18., false),
];
pub type Times = BTreeMap<&'static str, i64>;

pub fn method(id: i64) -> (i64, &'static str, f64, f64, bool) {
    METHODS
        .iter()
        .find(|m| m.0 == id)
        .copied()
        .unwrap_or(METHODS[0])
}

/// Minutes an authority adds to the calculated times in its published timetable.
/// Diyanet: Istanbul and Ankara, 19 dates across 2027. Dubai: iacad.gov.ae, 29 December 2026;
/// February and July 2026 from tables printed by whatson.ae and bayut.com.
fn official(method: i64, prayer: &str) -> i64 {
    match (method, prayer) {
        (13, "Sunrise") => -7,
        (13, "Dhuhr") => 5,
        (13, "Asr") => 4,
        (13, "Maghrib") => 7,
        (16, "Sunrise") => -4,
        (16, "Dhuhr" | "Maghrib") => 3,
        (16, "Asr") => 1,
        _ => 0,
    }
}

// Gregorian civil date conversion using the 400-year cycle.
pub fn date(day: i64) -> (i64, i64, i64) {
    let z = day + 719468;
    let era = z.div_euclid(146097);
    let doe = z.rem_euclid(146097);
    let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    let mut y = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = mp + if mp < 10 { 3 } else { -9 };
    y += i64::from(m <= 2);
    (y, m, d)
}
#[cfg(test)]
pub fn days(y: i64, m: i64, d: i64) -> i64 {
    let y = y - i64::from(m <= 2);
    let era = y.div_euclid(400);
    let yo = y.rem_euclid(400);
    let mp = m + if m > 2 { -3 } else { 9 };
    era * 146097 + yo * 365 + yo / 4 - yo / 100 + (153 * mp + 2) / 5 + d - 1 - 719468
}
pub fn iso(day: i64) -> String {
    let (y, m, d) = date(day);
    format!("{y:04}-{m:02}-{d:02}")
}
pub fn gregorian(day: i64) -> String {
    let (y, m, d) = date(day);
    let weekday = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ][(day + 3).rem_euclid(7) as usize];
    let month = [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ][m as usize - 1];
    format!("{weekday}, {d} {month} {y}")
}
fn sin(d: f64) -> f64 {
    d.to_radians().sin()
}
fn cos(d: f64) -> f64 {
    d.to_radians().cos()
}
fn sun(jd: f64) -> (f64, f64) {
    let d = jd - 2451545.;
    let g = (357.529 + 0.98560028 * d).rem_euclid(360.);
    let q = (280.459 + 0.98564736 * d).rem_euclid(360.);
    let l = (q + 1.915 * sin(g) + 0.020 * sin(2. * g)).rem_euclid(360.);
    let e = 23.439 - 0.00000036 * d;
    let ra = (cos(e) * sin(l)).atan2(cos(l)).to_degrees() / 15.;
    (
        (sin(e) * sin(l)).asin().to_degrees(),
        q / 15. - ra.rem_euclid(24.),
    )
}
pub fn calculate(
    day: i64,
    lat: f64,
    lon: f64,
    offset: i64,
    mid: i64,
    school: i64,
    adjust: &BTreeMap<String, i64>,
) -> Times {
    let (_, _, fajr, isha, fixed) = method(mid);
    let jd = day as f64 + 2440587.5 - lon / 360.;
    let noon = |t: f64| (12. - sun(jd + t / 24.).1).rem_euclid(24.);
    let angle = |a: f64, t: f64, sign: f64| {
        let dec = sun(jd + t / 24.).0;
        let x = (-sin(a) - sin(dec) * sin(lat)) / (cos(dec) * cos(lat));
        noon(t) + sign * x.acos().to_degrees() / 15.
    };
    let factor = if school == 1 { 2. } else { 1. };
    let asr = -(1. / (factor + (lat - sun(jd + 13. / 24.).0).abs().to_radians().tan()))
        .atan()
        .to_degrees();
    let mut t = [
        angle(fajr, 5., -1.),
        angle(0.833, 6., -1.),
        noon(12.),
        angle(asr, 13., 1.),
        angle(0.833, 18., 1.),
        if fixed {
            f64::NAN
        } else {
            angle(isha, 18., 1.)
        },
    ];
    for h in &mut t {
        *h += offset as f64 / 3600. - lon / 15.;
    }
    let night = (t[1] - t[4]).rem_euclid(24.);
    if night.is_finite() && night > 0. {
        let cap = fajr / 60. * night;
        if t[0].is_nan() || (t[1] - t[0]).rem_euclid(24.) > cap {
            t[0] = t[1] - cap;
        }
        let cap = isha / 60. * night;
        if !fixed && (t[5].is_nan() || (t[5] - t[4]).rem_euclid(24.) > cap) {
            t[5] = t[4] + cap;
        }
    }
    if fixed {
        t[5] = t[4] + isha / 60.;
    }
    let mut out: Times = ALL
        .into_iter()
        .zip(t)
        .filter(|(_, h)| h.is_finite())
        .map(|(name, h)| {
            (
                name,
                day * DAY
                    + ((h * 60. + 0.5).floor() as i64
                        + official(mid, name)
                        + adjust.get(name).copied().unwrap_or(0))
                        * 60,
            )
        })
        .collect();
    if let (Some(&m), Some(&i)) = (out.get("Maghrib"), out.get("Isha"))
        && i < m
    {
        out.insert("Isha", i + DAY);
    }
    out
}
#[derive(Clone, Copy)]
pub struct Next {
    pub name: &'static str,
    pub at: i64,
    pub start: i64,
}
pub fn next(now: i64, today: &Times, tomorrow: &Times, yesterday: &Times) -> Option<Next> {
    let mut prev = None;
    for name in PRAYERS {
        let Some(&at) = today.get(name) else {
            continue;
        };
        if at > now {
            return Some(Next {
                name,
                at,
                start: prev
                    .or_else(|| yesterday.get("Isha").copied())
                    .unwrap_or(at - 28800),
            });
        }
        prev = Some(at);
    }
    let &at = tomorrow.get("Fajr")?;
    Some(Next {
        name: "Fajr",
        at,
        start: prev.unwrap_or(at - 28800),
    })
}
pub fn current(now: i64, today: &Times) -> Option<&'static str> {
    PRAYERS
        .into_iter()
        .rev()
        .find(|n| today.get(n).is_some_and(|&at| at <= now))
        .filter(|&n| n != "Fajr" || today.get("Sunrise").is_none_or(|&at| now < at))
}
pub fn progress(now: i64, n: Next) -> f64 {
    if n.at <= n.start {
        0.
    } else {
        ((now - n.start) as f64 / (n.at - n.start) as f64).clamp(0., 1.)
    }
}
pub fn name(prayer: &str, ar: bool, day: i64) -> &str {
    if prayer == "Dhuhr" && (day + 3).rem_euclid(7) == 4 {
        return if ar { "الجمعة" } else { "Jumu'ah" };
    }
    if !ar {
        return prayer;
    }
    match prayer {
        "Fajr" => "الفجر",
        "Sunrise" => "الشروق",
        "Dhuhr" => "الظهر",
        "Asr" => "العصر",
        "Maghrib" => "المغرب",
        "Isha" => "العشاء",
        _ => prayer,
    }
}
pub fn clock(at: Option<i64>, clock24: bool) -> String {
    let Some(at) = at else {
        return "--:--".into();
    };
    let h = at.rem_euclid(DAY) / 3600;
    let m = at.rem_euclid(3600) / 60;
    if clock24 {
        format!("{h:02}:{m:02}")
    } else {
        format!(
            "{}:{m:02} {}",
            if h % 12 == 0 { 12 } else { h % 12 },
            if h < 12 { "AM" } else { "PM" }
        )
    }
}
pub fn countdown(seconds: i64, show_seconds: bool) -> String {
    let s = seconds.max(0);
    let (h, m, s) = (s / 3600, s / 60 % 60, s % 60);
    match (show_seconds, h, m) {
        (true, 0, 0) => format!("{s}s"),
        (true, 0, _) => format!("{m}m {s:02}s"),
        (true, _, _) => format!("{h}h {m:02}m {s:02}s"),
        (false, 0, 0) => "<1m".into(),
        (false, 0, _) => format!("{m}m"),
        (false, _, _) => format!("{h}h {m:02}m"),
    }
}
pub fn tabular(day: i64) -> [i64; 3] {
    let mut l = day + 2440588 - 1948440 + 10632;
    let n = (l - 1).div_euclid(10631);
    l = l - 10631 * n + 354;
    let j = ((10985 - l).div_euclid(5316)) * ((50 * l).div_euclid(17719))
        + (l.div_euclid(5670)) * ((43 * l).div_euclid(15238));
    l = l
        - ((30 - j).div_euclid(15)) * ((17719 * j).div_euclid(50))
        - j.div_euclid(16) * ((15238 * j).div_euclid(43))
        + 29;
    let m = (24 * l).div_euclid(709);
    [30 * n + j - 30, m, l - (709 * m).div_euclid(24)]
}
pub fn hijri([y, m, d]: [i64; 3], ar: bool) -> String {
    let en = [
        "Muharram",
        "Safar",
        "Rabi' al-Awwal",
        "Rabi' al-Thani",
        "Jumada al-Ula",
        "Jumada al-Akhirah",
        "Rajab",
        "Sha'ban",
        "Ramadan",
        "Shawwal",
        "Dhu al-Qi'dah",
        "Dhu al-Hijjah",
    ];
    let arabic = [
        "محرم",
        "صفر",
        "ربيع الأول",
        "ربيع الآخر",
        "جمادى الأولى",
        "جمادى الآخرة",
        "رجب",
        "شعبان",
        "رمضان",
        "شوال",
        "ذو القعدة",
        "ذو الحجة",
    ];
    if !(1..=12).contains(&m) {
        return String::new();
    }
    format!(
        "{d} {} {y} {}",
        if ar {
            arabic[m as usize - 1]
        } else {
            en[m as usize - 1]
        },
        if ar { "هـ" } else { "AH" }
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde::Deserialize;

    #[derive(Deserialize)]
    struct Case {
        day: [i64; 3],
        lat: f64,
        lon: f64,
        offset: i64,
        method: i64,
        school: i64,
        adjust: BTreeMap<String, i64>,
        prayers: BTreeMap<String, i64>,
        hijri: [i64; 3],
    }

    #[test]
    fn matches_python_3_3_5_across_locations_methods_and_seasons() {
        let cases: Vec<Case> =
            serde_json::from_str(include_str!("../tests/python-v3.3.5-schedule.json")).unwrap();
        for c in cases {
            let [y, m, d] = c.day;
            let day = days(y, m, d);
            assert_eq!(date(day), (y, m, d));
            let result: BTreeMap<_, _> =
                calculate(day, c.lat, c.lon, c.offset, c.method, c.school, &c.adjust)
                    .into_iter()
                    .map(|(n, v)| (n.to_owned(), v))
                    .collect();
            assert_eq!(
                result,
                c.prayers,
                "{} at {}, {} using method {}",
                iso(day),
                c.lat,
                c.lon,
                c.method
            );
            assert_eq!(tabular(day), c.hijri);
        }
    }

    #[test]
    fn matches_official_turkey_and_dubai_timetables_within_a_minute() {
        // namazvakitleri.diyanet.gov.tr (Istanbul, Ankara) and iacad.gov.ae (Dubai, December;
        // February is from whatson.ae and July from bayut.com).
        for (date, [lat, lon, offset, method], official) in [
            (
                "2027-01-01",
                [41.0082, 28.9784, 3., 13.],
                "06:50 08:22 13:12 15:32 17:53 19:19",
            ),
            (
                "2027-02-02",
                [41.0082, 28.9784, 3., 13.],
                "06:40 08:07 13:23 16:03 18:28 19:50",
            ),
            (
                "2027-03-06",
                [41.0082, 28.9784, 3., 13.],
                "06:00 07:24 13:21 16:32 19:07 20:25",
            ),
            (
                "2027-03-30",
                [41.0082, 28.9784, 3., 13.],
                "05:18 06:45 13:14 16:45 19:33 20:54",
            ),
            (
                "2027-04-23",
                [41.0082, 28.9784, 3., 13.],
                "04:32 06:07 13:08 16:54 19:58 21:27",
            ),
            (
                "2027-05-17",
                [41.0082, 28.9784, 3., 13.],
                "03:51 05:38 13:06 17:01 20:23 22:03",
            ),
            (
                "2027-06-18",
                [41.0082, 28.9784, 3., 13.],
                "03:24 05:25 13:10 17:10 20:46 22:37",
            ),
            (
                "2027-07-12",
                [41.0082, 28.9784, 3., 13.],
                "03:40 05:35 13:15 17:13 20:44 22:31",
            ),
            (
                "2027-08-05",
                [41.0082, 28.9784, 3., 13.],
                "04:14 05:56 13:15 17:08 20:24 21:59",
            ),
            (
                "2027-09-06",
                [41.0082, 28.9784, 3., 13.],
                "04:59 06:28 13:08 16:45 19:37 21:00",
            ),
            (
                "2027-10-08",
                [41.0082, 28.9784, 3., 13.],
                "05:36 07:00 12:57 16:08 18:43 20:02",
            ),
            (
                "2027-11-09",
                [41.0082, 28.9784, 3., 13.],
                "06:10 07:37 12:53 15:34 17:59 19:21",
            ),
            (
                "2027-12-11",
                [41.0082, 28.9784, 3., 13.],
                "06:39 08:11 13:02 15:22 17:43 19:09",
            ),
            (
                "2027-01-01",
                [39.9334, 32.8597, 3., 13.],
                "06:33 08:03 12:57 15:20 17:40 19:05",
            ),
            (
                "2027-03-02",
                [39.9334, 32.8597, 3., 13.],
                "05:52 07:14 13:06 16:14 18:47 20:05",
            ),
            (
                "2027-05-01",
                [39.9334, 32.8597, 3., 13.],
                "04:06 05:43 12:51 16:40 19:49 21:19",
            ),
            (
                "2027-06-30",
                [39.9334, 32.8597, 3., 13.],
                "03:21 05:16 12:57 16:55 20:28 22:15",
            ),
            (
                "2027-08-29",
                [39.9334, 32.8597, 3., 13.],
                "04:37 06:06 12:55 16:36 19:33 20:57",
            ),
            (
                "2027-10-28",
                [39.9334, 32.8597, 3., 13.],
                "05:41 07:05 12:37 15:32 18:00 19:18",
            ),
            (
                "2026-12-29",
                [25.2048, 55.2708, 4., 16.],
                "05:41 06:59 12:24 15:20 17:42 19:01",
            ),
            (
                "2026-02-18",
                [25.2048, 55.2708, 4., 16.],
                "05:34 06:48 12:36 15:50 18:18 19:32",
            ),
            (
                "2026-07-01",
                [25.2048, 55.2708, 4., 16.],
                "04:02 05:29 12:26 15:46 19:16 20:43",
            ),
        ] {
            let n: Vec<i64> = date.split('-').map(|v| v.parse().unwrap()).collect();
            let day = days(n[0], n[1], n[2]);
            let offset = offset as i64 * 3600;
            let ours = calculate(day, lat, lon, offset, method as i64, 0, &BTreeMap::new());
            for (name, time) in ALL.into_iter().zip(official.split(' ')) {
                let (h, m) = time.split_once(':').unwrap();
                let minutes = h.parse::<i64>().unwrap() * 60 + m.parse::<i64>().unwrap();
                let gap = (ours[name] - day * DAY) / 60 - minutes;
                assert!(gap.abs() <= 1, "{date} {name}: {gap} minutes from {time}");
            }
        }
    }

    #[test]
    fn sunrise_ends_fajr_and_next_prayer_crosses_midnight() {
        let today = BTreeMap::from([
            ("Fajr", 5 * 3600),
            ("Sunrise", 6 * 3600),
            ("Isha", 20 * 3600),
        ]);
        let tomorrow = BTreeMap::from([("Fajr", DAY + 5 * 3600)]);
        assert_eq!(current(5 * 3600, &today), Some("Fajr"));
        assert_eq!(current(6 * 3600, &today), None);
        let next = next(21 * 3600, &today, &tomorrow, &Times::new()).unwrap();
        assert_eq!(next.name, "Fajr");
        assert_eq!(next.at, DAY + 5 * 3600);
        assert_eq!(next.start, 20 * 3600);
    }
}
