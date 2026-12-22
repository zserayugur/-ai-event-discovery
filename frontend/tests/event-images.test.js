const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(
    path.join(__dirname, "../js/event-images.js"),
    "utf8"
);

function setup() {
    const timers = new Map();
    let nextTimer = 0;

    const context = {
        URL,
        window: {},
        setTimeout(fn) {
            const id = ++nextTimer;
            timers.set(id, fn);
            return id;
        },
        clearTimeout(id) {
            timers.delete(id);
        },
        document: {
            createElement(tag) {
                assert.equal(tag, "img");

                return {
                    src: "",
                    isConnected: true,
                    removed: false,
                    remove() {
                        this.removed = true;
                        this.isConnected = false;
                    },
                    removeAttribute(name) {
                        delete this[name];
                    }
                };
            }
        }
    };

    vm.runInNewContext(source, context);

    return {
        api: context.window.EventImages,
        timers,
        runTimers() {
            const pending = [...timers.values()];
            timers.clear();
            pending.forEach(fn => fn());
        }
    };
}

const validUrl = "https://example.com/event.jpg";

test("accepts valid HTTPS image", () => {
    const { api } = setup();
    assert.equal(api.resolveUrl(validUrl), validUrl);
});

test("accepts valid HTTP image", () => {
    const { api } = setup();
    assert.equal(
        api.resolveUrl("http://example.com/event.jpg"),
        "http://example.com/event.jpg"
    );
});

test("trims surrounding whitespace", () => {
    const { api } = setup();
    assert.equal(
        api.resolveUrl("  " + validUrl + "  "),
        validUrl
    );
});

for (const value of [
    null,
    undefined,
    "",
    "   ",
    123,
    "not-a-url",
    "/relative.jpg",
    "javascript:alert(1)",
    "data:image/png;base64,AAAA",
    "file:///image.jpg",
    "https://user:password@example.com/image.jpg",
    "https://bilet.cankaya.bel.tr/image.webp",
    "https://BILET.CANKAYA.BEL.TR./image.webp",
    "https://www.biletix.com/static/noimage.gif",
    "https://biletix.com/static/NOIMAGE.GIF?x=1"
]) {
    test(`rejects invalid or blocked URL: ${value}`, () => {
        const { api } = setup();
        assert.equal(api.resolveUrl(value), null);
    });
}

test("does not block real Biletix posters", () => {
    const { api } = setup();
    const url = "https://www.biletix.com/event/poster.jpg";
    assert.equal(api.resolveUrl(url), url);
});

test("invalid image creates no element", () => {
    const { api } = setup();
    assert.equal(api.create(null), null);
});

test("image loading attributes are preserved", () => {
    const { api } = setup();

    const image = api.create(validUrl, {
        alt: "Event poster",
        width: 320,
        height: 180
    });

    assert.equal(image.src, validUrl);
    assert.equal(image.alt, "Event poster");
    assert.equal(image.loading, "lazy");
    assert.equal(image.decoding, "async");
    assert.equal(image.referrerPolicy, "no-referrer");
    assert.equal(image.width, 320);
    assert.equal(image.height, 180);
});

test("invalid dimensions are ignored", () => {
    const { api } = setup();

    const image = api.create(validUrl, {
        width: -1,
        height: 180
    });

    assert.equal(image.width, undefined);
    assert.equal(image.height, undefined);
});

test("successful initial load does not retry", () => {
    const { api, timers } = setup();
    const image = api.create(validUrl);

    image.onload();

    assert.equal(timers.size, 0);
    assert.equal(image.onerror, null);
    assert.equal(image.removed, false);
});

test("first failure schedules one retry", () => {
    const { api, timers, runTimers } = setup();

    let fallbackCalls = 0;

    const image = api.create(validUrl, {
        onError() {
            fallbackCalls++;
        }
    });

    image.onerror();

    assert.equal(timers.size, 1);
    assert.equal(fallbackCalls, 0);

    runTimers();

    assert.equal(image.src, validUrl);
    assert.equal(fallbackCalls, 0);
});

test("successful retry prevents fallback", () => {
    const { api, timers, runTimers } = setup();

    let fallbackCalls = 0;

    const image = api.create(validUrl, {
        onError() {
            fallbackCalls++;
        }
    });

    image.onerror();
    runTimers();
    image.onload();

    assert.equal(fallbackCalls, 0);
    assert.equal(timers.size, 0);
    assert.equal(image.onerror, null);
});

test("second failure invokes fallback exactly once", () => {
    const { api, timers, runTimers } = setup();

    let fallbackCalls = 0;

    const image = api.create(validUrl, {
        onError(failedImage) {
            fallbackCalls++;
            assert.equal(failedImage, image);
        }
    });

    image.onerror();
    runTimers();
    image.onerror();

    assert.equal(fallbackCalls, 1);
    assert.equal(timers.size, 0);
    assert.equal(image.onerror, null);
});

test("second failure removes image without callback", () => {
    const { api, runTimers } = setup();

    const image = api.create(validUrl);

    image.onerror();
    runTimers();
    image.onerror();

    assert.equal(image.removed, true);
});

test("detached image is not retried", () => {
    const { api, runTimers } = setup();

    const image = api.create(validUrl);

    image.onerror();
    image.isConnected = false;
    image.src = "unchanged";

    runTimers();

    assert.equal(image.src, "unchanged");
});

test("successful load cancels scheduled retry", () => {
    const { api, timers } = setup();

    const image = api.create(validUrl);

    image.onerror();
    assert.equal(timers.size, 1);

    image.onload();

    assert.equal(timers.size, 0);
    assert.equal(image.onerror, null);
});
