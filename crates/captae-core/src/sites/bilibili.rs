//! 哔哩哔哩：视频本身交给 yt-dlp 读，这里管分 P 的几样（FIXES 第 18 项）。
//!
//! - 链接里没写 `?p=` 的视频页：让 yt-dlp 把各 P 当列表列出来，等用户选（[`parts`]）；各 P 的名字、时长、封面从分 P 接口补上（[`name_parts`]）
//! - 写了 `?p=` 的：只读那一 P，再查一次一共几 P，界面上写「第 2 P，共 5 P」（[`set`]）
//!
//! 完整下载时按字节范围请求（`--http-chunk-size`）是下载参数，在 `engine/ytdlp.rs` 的 `download_args` 里，用这里的 [`is_link`] 认链接。

use super::{Cx, Login, Site};
use crate::engine::ytdlp::{self, default_entry_title, Probed};
use crate::errors::{self, ErrorCode, Failure};
use crate::model::{Entry, PlaylistRef};
use futures_util::future::BoxFuture;
use crate::tr;
use serde_json::{json, Value};
use std::time::Duration;

/// 哔哩哔哩的链接（`bilibili.com`、它的子域名、`b23.tv`）
pub fn is_link(url: &str) -> bool {
    let Ok(u) = url::Url::parse(url.trim()) else { return false };
    let host = u.host_str().unwrap_or("").to_ascii_lowercase();
    host == "bilibili.com" || host.ends_with(".bilibili.com") || host == "b23.tv"
}

/// B 站多 P 视频：链接里没写 `?p=` 时把各 P 都列出来让用户选（FIXES 第 18 项）；写了就只读那一 P
pub fn parts(url: &str) -> bool {
    let Ok(u) = url::Url::parse(url.trim()) else { return false };
    let host = u.host_str().unwrap_or("").to_ascii_lowercase();
    (host == "bilibili.com" || host.ends_with(".bilibili.com")) && u.path().starts_with("/video/") && !u.query_pairs().any(|(k, _)| k == "p")
}

/// B 站 `…/video/BV…?p=2`：这一 P 属于哪个分 P 视频（整套的地址就是去掉 p 参数）
pub fn set_of(url: &str) -> Option<PlaylistRef> {
    let mut u = url::Url::parse(url.trim()).ok()?;
    let host = u.host_str()?.to_ascii_lowercase();
    if !(host == "bilibili.com" || host.ends_with(".bilibili.com")) || !u.path().starts_with("/video/") {
        return None;
    }
    let p = u.query_pairs().find(|(k, _)| k == "p").map(|(_, v)| v.to_string())?;
    let index = p.parse::<u32>().ok()?;
    let id = u.path().trim_start_matches("/video/").trim_end_matches('/').to_string();
    let rest: Vec<(String, String)> = u.query_pairs().filter(|(k, _)| k != "p").map(|(k, v)| (k.to_string(), v.to_string())).collect();
    u.set_query(None);
    if !rest.is_empty() {
        u.query_pairs_mut().extend_pairs(rest);
    }
    Some(PlaylistRef { id, url: u.to_string(), count: None, index: Some(index) })
}

/// B 站写了 `?p=` 的链接：再读一次分 P 列表，知道一共几 P（界面上写「第 2 P，共 5 P」，可以去选别的）。
/// 只有 1 P 的（分享链接常带 `?p=1`）不算分 P 视频；列表读不到时照旧，只是不写共几 P
pub async fn set(http: &reqwest::Client, url: &str) -> Option<PlaylistRef> {
    let mut set = set_of(url)?;
    let api = format!("https://api.bilibili.com/x/player/pagelist?bvid={}", set.id);
    let v: Option<Value> = async { http.get(&api).timeout(Duration::from_secs(10)).send().await.ok()?.json::<Value>().await.ok() }.await;
    set.count = v.as_ref().and_then(pagelist_count);
    (set.count != Some(1)).then_some(set)
}

/// B 站分 P 列表接口（`x/player/pagelist`）回来的 JSON → 一共几 P
pub fn pagelist_count(v: &Value) -> Option<u32> {
    if v.get("code").and_then(Value::as_i64).unwrap_or(0) != 0 {
        return None;
    }
    let n = v.get("data")?.as_array()?.len() as u32;
    (n > 0).then_some(n)
}

/// 分 P 列表里各条的名字、时长、封面：从分 P 接口补上（yt-dlp 只给「第 n 个」）
pub async fn name_parts(http: &reqwest::Client, url: &str, entries: &mut [Entry]) {
    let Some(bv) = url::Url::parse(url).ok().and_then(|u| u.path_segments().and_then(|mut s| s.nth(1).map(str::to_string))) else { return };
    let api = format!("https://api.bilibili.com/x/player/pagelist?bvid={bv}");
    let pages: Option<Vec<Value>> = async { http.get(&api).timeout(Duration::from_secs(10)).send().await.ok()?.json::<Value>().await.ok()?.get("data")?.as_array().cloned() }.await;
    for e in entries.iter_mut() {
        let p = pages.as_ref().and_then(|ps| ps.iter().find(|x| x.get("page").and_then(Value::as_u64) == Some(e.n as u64)));
        let part = p.and_then(|x| x.get("part")).and_then(Value::as_str).filter(|s| !s.is_empty());
        e.title = match part {
            Some(t) => format!("P{} {t}", e.n),
            None if e.title == default_entry_title(e.n) => format!("P{}", e.n),
            None => e.title.clone(),
        };
        if e.dur.is_none() {
            e.dur = p.and_then(|x| x.get("duration")).and_then(Value::as_f64);
        }
        if e.thumb.is_none() {
            e.thumb = p.and_then(|x| x.get("first_frame")).and_then(Value::as_str).map(str::to_string);
        }
    }
}

// ------------------------------------------------------------------ 直播间

/// 直播间的房间号：`live.bilibili.com/<房间号>`（短号也行）、`/h5/<房间号>`、`/blanc/<房间号>`
pub fn room_id(url: &str) -> Option<String> {
    let u = url::Url::parse(url.trim()).ok()?;
    if !u.host_str()?.eq_ignore_ascii_case("live.bilibili.com") {
        return None;
    }
    let p: Vec<&str> = u.path_segments()?.filter(|x| !x.is_empty()).collect();
    let id = match p.as_slice() {
        ["h5" | "blanc", id, ..] | [id, ..] => *id,
        _ => return None,
    };
    (!id.is_empty() && id.len() <= 20 && id.chars().all(|c| c.is_ascii_digit())).then(|| id.to_string())
}

/// 直播间现在的样子
#[derive(Debug, Clone, Default)]
pub struct Room {
    /// 长号（同一个直播间有短号的，两个号读出来是同一个）
    pub id: String,
    pub uid: i64,
    pub title: String,
    pub cover: Option<String>,
    /// 正在播的这一场什么时候开始的（网站给的字，每次开播都变）；没在播是 None。轮播投稿视频的不算在播
    pub since: Option<String>,
}

async fn api(http: &reqwest::Client, path: &str) -> Result<Value, Failure> {
    let host = crate::live::test_origin().unwrap_or_else(|| "https://api.live.bilibili.com".into());
    let url = format!("{host}{path}");
    let fail = |e: reqwest::Error| errors::from_anyhow(&anyhow::Error::new(e), &url);
    let r = http.get(&url).header("Referer", "https://live.bilibili.com/").timeout(Duration::from_secs(20)).send().await.map_err(fail)?;
    if matches!(r.status().as_u16(), 412 | 429) {
        return Err(Failure::new(ErrorCode::RateLimited, tr!("哔哩哔哩嫌查得太勤，过一会儿再查"), format!("{url}: {}", r.status())));
    }
    r.json().await.map_err(fail)
}

/// 查一个直播间（`room/v1/Room/get_info`，不用登录）
pub async fn room(http: &reqwest::Client, id: &str) -> Result<Room, Failure> {
    room_of(&api(http, &format!("/room/v1/Room/get_info?room_id={id}")).await?, id)
}

fn room_of(v: &Value, id: &str) -> Result<Room, Failure> {
    let code = v["code"].as_i64().unwrap_or(-1);
    let d = &v["data"];
    let Some(room) = d["room_id"].as_i64().filter(|_| code == 0) else {
        let raw = format!("bilibili live {id}: code={code} {}", v["message"].as_str().unwrap_or_default());
        // 1：没有这个房间；别的多半是被风控了，不能当成房间没了
        return Err(if code == 1 { Failure::new(ErrorCode::Unavailable, tr!("没有找到这个哔哩哔哩直播间，检查一下链接"), raw) } else { Failure::new(ErrorCode::NeedVerify, tr!("哔哩哔哩没有返回直播间的信息，过一会儿再试"), raw) });
    };
    let s = |k: &str| d[k].as_str().map(str::trim).filter(|x| !x.is_empty()).map(str::to_string);
    Ok(Room {
        id: room.to_string(),
        uid: d["uid"].as_i64().unwrap_or(0),
        title: s("title").unwrap_or_default(),
        cover: s("user_cover").or_else(|| s("keyframe")),
        since: (d["live_status"].as_i64() == Some(1)).then(|| s("live_time")).flatten(),
    })
}

/// 主播的名字和头像
pub async fn anchor(http: &reqwest::Client, uid: i64) -> Result<(String, Option<String>), Failure> {
    let v = api(http, &format!("/live_user/v1/Master/info?uid={uid}")).await?;
    let i = &v["data"]["info"];
    match i["uname"].as_str().filter(|n| !n.is_empty()) {
        Some(n) => Ok((n.to_string(), i["face"].as_str().filter(|f| !f.is_empty()).map(str::to_string))),
        None => Err(Failure::new(ErrorCode::Unknown, tr!("没有读到主播的名字"), format!("bilibili live: Master/info {uid}: {}", v["code"]))),
    }
}

/// 直播的各档补上高度。yt-dlp 只给档位的名字、不给分辨率，选「1080p」「720p」就一档都对不上，总是录最高的；
/// 存 MP4 时又先挑 H.264，哪场直播的 4K 只有 HEVC 就会录成 1080p。按网站给这一档的叫法填（竖屏的填短边），原画多半是 1080p
fn name_heights(raw: &mut Value) {
    for f in raw.get_mut("formats").and_then(Value::as_array_mut).into_iter().flatten() {
        if f["height"].is_u64() {
            continue;
        }
        // 同一档有几条线路时，yt-dlp 在后面加编号：`source-3`
        let h = match f["format_id"].as_str().and_then(|id| id.split('-').next()) {
            Some("dolby" | "4K") => 2160,
            Some("source" | "blue_ray") => 1080,
            Some("ultra_high_res") => 720,
            Some("high_res") => 480,
            Some("low") => 360,
            _ => continue,
        };
        f["height"] = json!(h);
    }
}

/// 哔哩哔哩的站点模块：自己不读（交给 yt-dlp），只在 yt-dlp 前后补上分 P 的几样
pub struct Bilibili;

impl Site for Bilibili {
    fn key(&self) -> &'static str {
        "bilibili"
    }

    fn matches(&self, url: &str) -> bool {
        is_link(url)
    }

    fn login(&self) -> Login {
        Login::Optional
    }

    /// 视频交给 yt-dlp。直播间也是它读，读到以后补上主播的名字（yt-dlp 只给直播间的标题，录下来的文件看不出是谁的）
    fn probe<'a>(&'a self, cx: &'a Cx<'a>, url: &'a str) -> BoxFuture<'a, Option<Result<Probed, Failure>>> {
        Box::pin(async move {
            let id = room_id(url)?;
            // 读不到（被风控、网断了）的话照旧全交给 yt-dlp
            let known = async {
                let r = room(cx.http, &id).await?;
                let who = anchor(cx.http, r.uid).await?;
                Ok::<_, Failure>((r, who))
            }
            .await;
            if let Ok((r, (name, face))) = &known {
                if r.since.is_none() {
                    return Some(Err(crate::live::not_live("哔哩哔哩", name, face.clone(), format!("bilibili live {id}: not live"))));
                }
            }
            let mut r = ytdlp::probe_generic(cx, url).await;
            if let Ok(Probed::Video { info, raw, .. }) = &mut r {
                name_heights(raw);
                if let Ok((_, name)) = &known {
                    let title = crate::live::name_title(&name.0, raw["title"].as_str().unwrap_or_default());
                    for k in ["uploader", "channel"] {
                        raw[k] = json!(name.0);
                    }
                    raw["title"] = json!(title);
                    *info = ytdlp::info_from_json(raw);
                }
            }
            Some(r)
        })
    }

    fn keeps_playlist(&self, url: &str) -> bool {
        parts(url)
    }

    fn playlist_of<'a>(&'a self, http: &'a reqwest::Client, url: &'a str) -> BoxFuture<'a, Option<PlaylistRef>> {
        Box::pin(set(http, url))
    }

    fn name_entries<'a>(&'a self, http: &'a reqwest::Client, url: &'a str, entries: &'a mut [Entry]) -> BoxFuture<'a, ()> {
        Box::pin(async move {
            if parts(url) {
                name_parts(http, url, entries).await;
            }
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn live_heights() {
        let mut v = json!({"formats": [
            {"format_id": "ultra_high_res-0"}, {"format_id": "blue_ray"}, {"format_id": "source-3"}, {"format_id": "4K-1"},
            {"format_id": "4K-2", "height": 1440}, {"format_id": "hls-1"}
        ]});
        name_heights(&mut v);
        let h: Vec<_> = v["formats"].as_array().unwrap().iter().map(|f| f["height"].as_u64()).collect();
        assert_eq!(h, [Some(720), Some(1080), Some(1080), Some(2160), Some(1440), None]);
        let mut none = json!({"title": "a"});
        name_heights(&mut none);
        assert_eq!(none, json!({"title": "a"}));
    }

    #[test]
    fn live_rooms() {
        for (u, id) in [("https://live.bilibili.com/545068?spm=1", "545068"), ("https://live.bilibili.com/h5/6", "6"), ("https://live.bilibili.com/blanc/6?x", "6")] {
            assert_eq!(room_id(u).as_deref(), Some(id), "{u}");
        }
        for u in ["https://live.bilibili.com/", "https://live.bilibili.com/p/eden/area-tags", "https://www.bilibili.com/video/BV1xx411c7mD", "https://live.douyin.com/80017709309"] {
            assert_eq!(room_id(u), None, "{u}");
        }
        let v = |st: i64| json!({"code": 0, "data": {"room_id": 7734200, "uid": 50329118, "title": "恭喜", "user_cover": "https://i0.hdslb.com/a.jpg", "live_status": st, "live_time": if st == 1 { "2026-12-30 13:30:16" } else { "0000-00-00 00:00:00" }}});
        let on = room_of(&v(1), "6").unwrap();
        assert_eq!((on.id.as_str(), on.since.as_deref()), ("7734200", Some("2026-12-30 13:30:16")));
        // 2 是轮播投稿视频，不算开播
        assert_eq!((room_of(&v(2), "6").unwrap().since, room_of(&v(0), "6").unwrap().since), (None, None));
        assert_eq!(room_of(&json!({"code": 1, "message": "未找到该房间", "data": []}), "9").unwrap_err().code, ErrorCode::Unavailable);
        assert_eq!(room_of(&json!({"code": -352, "message": "-352"}), "9").unwrap_err().code, ErrorCode::NeedVerify);
    }
}
