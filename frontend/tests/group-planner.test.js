const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(
    path.join(__dirname, "../events/group-planner-groups.js"),
    "utf8"
);

const start = source.indexOf("    function slotTimestamp(value)");
const end = source.indexOf("    async function openSlotEvents(", start);

assert.ok(start >= 0 && end > start);

const context = vm.createContext({});

vm.runInContext(source.slice(start, end), context);

const { slotTimestamp, eventFitsSlot } = context;

const interval = {
    start: "2026-12-26T18:00:00+03:00",
    end: "2026-12-26T22:00:00+03:00"
};

function fits(start, end) {
    return eventFitsSlot({
        start_date: start,
        end_date: end
    }, interval);
}

test("naive timestamps use Turkey time", () => {
    assert.equal(
        slotTimestamp("2026-12-26T18:00:00"),
        Date.parse("2026-12-26T15:00:00Z")
    );
});

test("explicit UTC offset is preserved", () => {
    assert.equal(
        slotTimestamp("2026-12-26T18:00:00+03:00"),
        slotTimestamp("2026-12-26T15:00:00Z")
    );
});

test("missing timestamp returns NaN", () => {
    assert.ok(Number.isNaN(slotTimestamp(null)));
});

test("invalid timestamp returns NaN", () => {
    assert.ok(Number.isNaN(slotTimestamp("invalid")));
});

test("event inside interval is accepted", () => {
    assert.equal(fits(
        "2026-12-26T19:00:00",
        "2026-12-26T21:00:00"
    ), true);
});

test("event starting at lower boundary is accepted", () => {
    assert.equal(fits(
        "2026-12-26T18:00:00",
        "2026-12-26T20:00:00"
    ), true);
});

test("event ending at upper boundary is accepted", () => {
    assert.equal(fits(
        "2026-12-26T20:00:00",
        "2026-12-26T22:00:00"
    ), true);
});

test("event starting at upper boundary is rejected", () => {
    assert.equal(fits(
        "2026-12-26T22:00:00",
        null
    ), false);
});

test("event starting too early is rejected", () => {
    assert.equal(fits(
        "2026-12-26T17:59:00",
        "2026-12-26T19:00:00"
    ), false);
});

test("event ending too late is rejected", () => {
    assert.equal(fits(
        "2026-12-26T21:00:00",
        "2026-12-26T22:01:00"
    ), false);
});

test("unknown end is accepted when start fits", () => {
    assert.equal(fits(
        "2026-12-26T19:00:00",
        null
    ), true);
});

test("equal start and end follow unknown-end policy", () => {
    assert.equal(fits(
        "2026-12-26T19:00:00",
        "2026-12-26T19:00:00"
    ), true);
});

test("unknown end does not allow an out-of-slot start", () => {
    assert.equal(fits(
        "2026-12-26T23:00:00",
        null
    ), false);
});

test("invalid start is rejected", () => {
    assert.equal(fits("invalid", null), false);
});

test("UTC event timestamps match Turkey interval", () => {
    assert.equal(fits(
        "2026-12-26T16:00:00Z",
        "2026-12-26T18:00:00Z"
    ), true);
});

test("separate intervals do not mix events", () => {
    const event = {
        start_date: "2026-12-26T19:00:00",
        end_date: null
    };

    assert.equal(eventFitsSlot(event, {
        start: "2026-12-26T19:00:00+03:00",
        end: "2026-12-26T19:30:00+03:00"
    }), true);

    assert.equal(eventFitsSlot(event, {
        start: "2026-12-26T20:00:00+03:00",
        end: "2026-12-26T22:00:00+03:00"
    }), false);
});


function createPickerHarness(get) {
    function element() {
        return {
            children: [],
            dataset: {},
            isConnected: true,
            textContent: "",
            appendChild(child) {
                this.children.push(child);
                return child;
            },
            setAttribute() {},
            querySelector() {
                return null;
            }
        };
    }

    const ctx = vm.createContext({
        currentGroup: { id: 1, is_owner: true },
        Api: { get },
        el: (tag, cls, value) => {
            const node = element();
            node.textContent = value || "";
            return node;
        },
        btn: () => element(),
        createEventCard: event => ({
            ...element(),
            eventId: event.id
        }),
        syncSelectionButtons() {},
        errorText: error => error.message
    });

    const begin = source.indexOf("    function slotTimestamp(value)");
    const finish = source.indexOf("    function renderCommon(data)", begin);

    assert.ok(begin >= 0 && finish > begin);

    vm.runInContext(source.slice(begin, finish), ctx);

    return { ctx, slot: element() };
}

function sampleEvent(id, hour = "19") {
    return {
        id,
        start_date: "2026-12-26T" + hour + ":00:00",
        end_date: null
    };
}

test("slot picker reads all API pages", async () => {
    const calls = [];

    const { ctx, slot } = createPickerHarness(async url => {
        calls.push(url);
        const page = Number(new URL(
            url, "http://localhost"
        ).searchParams.get("page"));

        return {
            data: {
                events: page === 1
                    ? Array.from({ length: 100 }, (_, i) =>
                        sampleEvent(i + 1))
                    : [sampleEvent(101)]
            },
            pagination: { total_pages: 2 }
        };
    });

    await ctx.openSlotEvents(interval, slot, 1);

    assert.equal(calls.length, 2);
    assert.equal(slot.children[0].children[1].children.length, 101);
});

test("slot picker deduplicates and filters across pages", async () => {
    let page = 0;

    const { ctx, slot } = createPickerHarness(async () => {
        page++;

        return {
            data: {
                events: page === 1
                    ? [sampleEvent(1), sampleEvent(2, "23")]
                    : [sampleEvent(1), sampleEvent(3)]
            },
            pagination: { total_pages: 2 }
        };
    });

    await ctx.openSlotEvents(interval, slot, 1);

    const cards = slot.children[0].children[1].children;

    assert.equal(cards.length, 2);
    assert.equal(cards[0].eventId, 1);
    assert.equal(cards[1].eventId, 3);
});

test("slot picker ignores response after group changes", async () => {
    let resolveRequest;

    const { ctx, slot } = createPickerHarness(() =>
        new Promise(resolve => { resolveRequest = resolve; })
    );

    const pending = ctx.openSlotEvents(interval, slot, 1);

    ctx.currentGroup = { id: 2, is_owner: true };

    resolveRequest({
        data: { events: [sampleEvent(1)] },
        pagination: { total_pages: 1 }
    });

    await pending;

    assert.equal(slot.children[0].children.length, 1);
});

test("slot picker handles empty results", async () => {
    const { ctx, slot } = createPickerHarness(async () => ({
        data: { events: [] },
        pagination: { total_pages: 0 }
    }));

    await ctx.openSlotEvents(interval, slot, 1);

    assert.equal(slot.children[0].children[1].children.length, 0);
});

test("slot picker handles API failure", async () => {
    const { ctx, slot } = createPickerHarness(async () => {
        throw new Error("Network failure");
    });

    await ctx.openSlotEvents(interval, slot, 1);

    assert.equal(
        slot.children[0].children[0].textContent,
        "Network failure"
    );
});
