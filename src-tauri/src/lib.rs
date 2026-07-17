// The Analyst's Desk — native backend.
// Exposes one command, `fetch_jobs`, which calls the Apify Actor from Rust.
// Doing the HTTP from the native side means the webview never hits a CORS
// wall, and the token only travels from the app to Apify.

#[tauri::command]
async fn fetch_jobs(token: String, input: serde_json::Value, actor: Option<String>) -> Result<serde_json::Value, String> {
    if token.trim().is_empty() {
        return Err("No Apify token provided.".into());
    }
    // Default to the cheaper "feed" actor; only allow known fantastic-jobs slugs.
    let slug = actor.unwrap_or_default();
    let slug = match slug.as_str() {
        "fantastic-jobs~career-site-job-listing-api" => "fantastic-jobs~career-site-job-listing-api",
        _ => "fantastic-jobs~career-site-job-listing-feed",
    };
    let url = format!(
        "https://api.apify.com/v2/acts/{}/run-sync-get-dataset-items?token={}",
        slug,
        token.trim()
    );
    let client = reqwest::Client::builder()
        .user_agent("AnalystsDesk/1.0")
        .build()
        .map_err(|e| e.to_string())?;

    let resp = client
        .post(&url)
        .json(&input)
        .send()
        .await
        .map_err(|e| format!("Network error contacting Apify: {e}"))?;

    let status = resp.status();
    if !status.is_success() {
        let body = resp.text().await.unwrap_or_default();
        let snippet: String = body.chars().take(220).collect();
        return Err(format!("Apify returned {}: {}", status.as_u16(), snippet));
    }

    resp.json::<serde_json::Value>()
        .await
        .map_err(|e| format!("Could not parse Apify response: {e}"))
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![fetch_jobs])
        .run(tauri::generate_context!())
        .expect("error while running The Analyst's Desk");
}
