// Browserless REST /function runs this fixed script. Context contains data only.
export default async ({ page, context }) => {
  const { url, viewport, width, height } = context;
  const origin = new URL(url).origin;
  await page.setViewport({ width, height, deviceScaleFactor: 1,
    isMobile: viewport === "mobile", hasTouch: viewport === "mobile" });
  if (viewport === "mobile") {
    const agent = await page.browser().userAgent();
    await page.setUserAgent(agent.replace("X11; Linux x86_64", "Linux; Android 13; Pixel 7")
      .replace(/ (HeadlessChrome|Chrome)\//, " Chrome/").replace(" Safari/", " Mobile Safari/"));
  }
  await page.setBypassServiceWorker(true);
  await page.setRequestInterception(true);
  page.on("request", (request) => {
    const target = new URL(request.url());
    const navigation = request.isNavigationRequest();
    const network = ["http:", "https:"].includes(target.protocol);
    const inline = ["blob:", "data:"].includes(target.protocol);
    const method = ["GET", "HEAD"].includes(request.method());
    const allowed = navigation
      ? network && target.origin === origin && request.frame() === page.mainFrame()
      : network || inline;
    return method && allowed ? request.continue() : request.abort();
  });

  const response = await page.goto(url, { waitUntil: "networkidle2", timeout: 12000 });
  if (!response || !response.ok() || new URL(page.url()).origin !== origin ||
      !response.headers()["content-type"]?.includes("text/html")) {
    throw new Error("Page could not be rendered as public HTML on the submitted origin.");
  }
  const dom = await page.evaluate(() => {
    const elements = [];
    for (const element of document.querySelectorAll("h1,h2,h3,nav,button,a,p")) {
      const style = getComputedStyle(element);
      const rect = element.getBoundingClientRect();
      if (!rect.width || !rect.height || style.visibility === "hidden") continue;
      elements.push({
        tag: element.tagName.toLowerCase(),
        text: (element.innerText || element.getAttribute("aria-label") || "").trim().slice(0, 140),
        inNavigation: Boolean(element.closest("nav")),
        fontSize: style.fontSize.slice(0, 120),
        color: style.color.slice(0, 120),
        background: style.backgroundColor.slice(0, 120),
        margin: style.margin.slice(0, 120),
        padding: style.padding.slice(0, 120),
        x: Math.round(rect.x), y: Math.round(rect.y), width: Math.round(rect.width),
      });
      if (elements.length === 32) break;
    }
    const root = document.documentElement;
    return { elements, page_height: root.scrollHeight, scroll_width: root.scrollWidth };
  });
  const screenshots = [];
  // At most two readable viewport sections. Record the page height so the UI can disclose truncation.
  for (let y = 0; y < Math.min(dom.page_height, height * 2); y += height) {
    await page.evaluate((top) => window.scrollTo({ top, behavior: "instant" }), y);
    for (const quality of [72, 48, 25]) {
      const image = await page.screenshot({ type: "jpeg", encoding: "base64", quality });
      if (image.length <= 199970) {
        screenshots.push("data:image/jpeg;base64," + image);
        break;
      }
    }
    if (screenshots.length !== Math.floor(y / height) + 1) throw new Error("Screenshot is too large.");
  }
  return { viewport, screenshots, ...dom };
};
