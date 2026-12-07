#!/usr/bin/env node
/* 09b-para-track.js：零長度段落點擊行為回歸測試（不需 jsdom）。
 * 用法：node tool/word2ebook/tests/para_track_harness.js
 */
'use strict';

var fs = require('fs');
var path = require('path');
var vm = require('vm');
var SRC = path.resolve(__dirname, '..', 'assets', 'js', 'modules',
    '09b-para-track.js');
var PARA_SELECTOR = '.para-block[data-start], .para-block[data-para-zero]';
var failures = [];

function check(label, condition, detail) {
    if (condition) console.log('PASS  ' + label);
    else {
        console.log('FAIL  ' + label + (detail !== undefined ? '  →  ' + detail : ''));
        failures.push(label);
    }
}

function classList(initial) {
    var values = new Set(initial || []);
    return {
        add: function (name) { values.add(name); },
        remove: function (name) { values.delete(name); },
        contains: function (name) { return values.has(name); },
        toggle: function (name, force) {
            var on = force === undefined ? !values.has(name) : !!force;
            if (on) values.add(name); else values.delete(name);
            return on;
        }
    };
}

function element(tag, options) {
    options = options || {};
    var el = {
        tagName: tag,
        attrs: options.attrs || {},
        classList: classList(options.classes),
        children: [],
        listeners: {},
        h2: options.h2 || null,
        parentNode: {
            insertBefore: function (child) { child.inserted = true; }
        },
        hasAttribute: function (name) {
            return Object.prototype.hasOwnProperty.call(this.attrs, name);
        },
        getAttribute: function (name) {
            return this.hasAttribute(name) ? this.attrs[name] : null;
        },
        setAttribute: function (name, value) { this.attrs[name] = String(value); },
        addEventListener: function (type, fn) {
            (this.listeners[type] || (this.listeners[type] = [])).push(fn);
        },
        appendChild: function (child) { this.children.push(child); },
        querySelector: function (selector) {
            if (selector === 'input[type="checkbox"]') {
                return this.children.filter(function (c) { return c.type === 'checkbox'; })[0] || null;
            }
            return null;
        },
        closest: function (selector) {
            if (selector === 'h2') return this.tagName === 'H2' ? this : this.h2;
            if (selector.indexOf('.qa-actions') === 0) return null;
            if (selector.indexOf('.para-block') === 0 &&
                    this.classList.contains('para-block')) return this;
            return null;
        },
        getBoundingClientRect: function () {
            return options.rect || { top: 100, height: 40 };
        }
    };
    return el;
}

function fixture(trackOn) {
    var h21 = element('H2');
    var h22 = element('H2');
    var btn1 = element('BUTTON', { classes: ['qa-play'], h2: h21 });
    var btn2 = element('BUTTON', { classes: ['qa-play'], h2: h22 });
    var p1 = element('P', { classes: ['para-block'],
        attrs: { 'data-start': '10', 'data-end': '20' },
        rect: { top: 100, height: 200 } });
    var zero1 = element('P', { classes: ['para-block'],
        attrs: { 'data-para-zero': 'true' }, rect: { top: 300, height: 50 } });
    var zero2 = element('P', { classes: ['para-block'],
        attrs: { 'data-para-zero': 'true' }, rect: { top: 350, height: 50 } });
    var p2 = element('P', { classes: ['para-block'],
        attrs: { 'data-start': '30', 'data-end': '40' },
        rect: { top: 400, height: 100 } });
    var zeroEnd = element('P', { classes: ['para-block'],
        attrs: { 'data-para-zero': 'true' } });
    var untimed = element('P', { classes: ['para-block'] });
    var p3 = element('P', { classes: ['para-block'],
        attrs: { 'data-start': '5', 'data-end': '15' } });
    var zeroAfter = element('P', { classes: ['para-block'],
        attrs: { 'data-para-zero': 'true' } });
    var walk = [h21, p1, zero1, zero2, p2, zeroEnd, untimed,
        h22, p3, zeroAfter];
    var selectable = walk.filter(function (el) {
        return el.classList.contains('para-block') &&
            (el.hasAttribute('data-start') || el.hasAttribute('data-para-zero'));
    });
    var listeners = {};
    var clock = { now: 10000 };
    var plays = [];
    var seeks = [];
    var scrollCalls = [];
    var active = null;
    var audio = {
        readyState: 1,
        paused: true,
        currentTime: 0,
        listeners: {},
        addEventListener: function (type, fn) {
            (this.listeners[type] || (this.listeners[type] = [])).push(fn);
        },
        play: function () { this.paused = false; return Promise.resolve(); }
    };
    var qa = {
        audio: audio,
        play: function (btn) { plays.push(btn); active = btn; audio.paused = false; },
        seekAbs: function (time) { seeks.push(time); audio.currentTime = time; },
        getActiveButton: function () { return active; }
    };
    var body = element('BODY');
    var store = { paraTrackEnabled: trackOn === false ? '0' : '1' };
    var sandbox = {
        console: console,
        Map: Map,
        Set: Set,
        Promise: Promise,
        Date: { now: function () { return clock.now; } },
        isFinite: isFinite,
        parseFloat: parseFloat,
        NodeFilter: { SHOW_ELEMENT: 1 },
        localStorage: {
            getItem: function (key) { return store[key] == null ? null : store[key]; },
            setItem: function (key, value) { store[key] = value; }
        },
        document: {
            body: body,
            querySelectorAll: function (selector) {
                if (selector === PARA_SELECTOR) return selectable;
                if (selector === 'h2 .qa-play') return [btn1, btn2];
                return [];
            },
            createTreeWalker: function () {
                var index = -1;
                return {
                    currentNode: null,
                    nextNode: function () {
                        index += 1;
                        this.currentNode = walk[index] || null;
                        return this.currentNode;
                    }
                };
            },
            createElement: function (tag) { return element(tag.toUpperCase()); },
            addEventListener: function (type, fn) {
                (listeners[type] || (listeners[type] = [])).push(fn);
            }
        },
        pageYOffset: 1000,
        innerHeight: 800,
        scrollTo: function (options) { scrollCalls.push(options); },
        getSelection: function () { return { isCollapsed: true }; },
        W2E: { qaAudio: qa }
    };
    sandbox.window = sandbox;
    vm.createContext(sandbox);
    vm.runInContext(fs.readFileSync(SRC, 'utf8'), sandbox, { filename: SRC });

    function fire(type, el) {
        (listeners[type] || []).forEach(function (fn) {
            fn({ target: el, clientX: 10, clientY: 10 });
        });
    }
    function fireAudio(type) {
        (audio.listeners[type] || []).forEach(function (fn) { fn(); });
    }
    return {
        btn1: btn1, btn2: btn2, p1: p1, p2: p2, p3: p3,
        zero1: zero1, zero2: zero2, zeroEnd: zeroEnd,
        zeroAfter: zeroAfter, untimed: untimed,
        plays: plays, seeks: seeks, scrollCalls: scrollCalls, audio: audio,
        click: function (el) { fire('mousedown', el); fire('click', el); },
        advance: function (ms) { clock.now += ms; },
        timeUpdate: function () { fireAudio('timeupdate'); }
    };
}

(function () {
    var env = fixture();
    check('零長度段在後面有可播放段時可點',
        env.zero1.classList.contains('para-clickable') &&
        env.zero2.classList.contains('para-clickable'));
    check('講尾零長度段與無標記段不顯示可點游標',
        !env.zeroEnd.classList.contains('para-clickable') &&
        !env.zeroAfter.classList.contains('para-clickable') &&
        !env.untimed.classList.contains('para-clickable'));

    env.click(env.zero1);
    check('點零長度段會啟動所屬講次', env.plays.length === 1 && env.plays[0] === env.btn1);
    check('連續零長度段一路略過，從下一段起點播放',
        env.seeks.length === 1 && env.seeks[0] === 30, JSON.stringify(env.seeks));
    check('立即高亮實際開播的下一段',
        env.p2.classList.contains('para-active') &&
        !env.zero1.classList.contains('para-active'));
    check('零長度點擊只對齊實際播放段，不保留前段而捲回原處',
        env.scrollCalls.length === 1 && env.scrollCalls[0].top === 1224,
        JSON.stringify(env.scrollCalls));

    env.click(env.zero2);
    check('同講再次點零長度段仍 seek 下一段', env.seeks.join(',') === '30,30');
    check('同講點擊不重載音檔', env.plays.length === 1, String(env.plays.length));

    env.click(env.p1);
    check('一般段落仍從自己的起點播放', env.seeks.join(',') === '30,30,10');
    check('一般段落高亮自己', env.p1.classList.contains('para-active'));

    env.click(env.p2);
    check('一般段落點擊仍沿用保留前段的定位規則',
        env.scrollCalls.length === 3 && env.scrollCalls[2].top === 1176,
        JSON.stringify(env.scrollCalls));

    var before = env.seeks.length;
    env.click(env.zeroEnd);
    env.click(env.zeroAfter);
    check('講尾零長度段不播放，也不跨到下一講',
        env.seeks.length === before && env.plays.length === 1);

    var off = fixture(false);
    off.click(off.zero1);
    check('段落跟播關閉時，零長度段點擊不啟動播放',
        off.plays.length === 0 && off.seeks.length === 0);

    var race = fixture();
    race.click(race.zero1);
    race.audio.currentTime = 10; // 模擬 seek 前送出的舊時間事件
    race.advance(300);
    race.timeUpdate();
    check('平滑捲動期間，舊 timeupdate 不得把目標拉回前段',
        race.p2.classList.contains('para-active') &&
        !race.p1.classList.contains('para-active') && race.scrollCalls.length === 1,
        JSON.stringify(race.scrollCalls));
    race.advance(801);
    race.timeUpdate();
    check('定位保護結束後恢復正常時間跟播',
        race.p1.classList.contains('para-active') && race.scrollCalls.length === 2,
        JSON.stringify(race.scrollCalls));

    if (failures.length) {
        console.error('\n' + failures.length + ' 項失敗');
        process.exit(1);
    }
    console.log('\n全部通過');
})();
