/**
* @vue/shared v3.5.47
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
// @__NO_SIDE_EFFECTS__
function makeMap(str) {
  const map = /* @__PURE__ */ Object.create(null);
  for (const key of str.split(",")) map[key] = 1;
  return (val) => val in map;
}

const EMPTY_OBJ = {};
const EMPTY_ARR = [];
const NOOP = () => {
};
const NO = () => false;
const isOn = (key) => key.charCodeAt(0) === 111 && key.charCodeAt(1) === 110 && // uppercase letter
(key.charCodeAt(2) > 122 || key.charCodeAt(2) < 97);
const isModelListener = (key) => key.startsWith("onUpdate:");
const extend = Object.assign;
const remove = (arr, el) => {
  const i = arr.indexOf(el);
  if (i > -1) {
    arr.splice(i, 1);
  }
};
const hasOwnProperty$1 = Object.prototype.hasOwnProperty;
const hasOwn = (val, key) => hasOwnProperty$1.call(val, key);
const isArray$1 = Array.isArray;
const isMap = (val) => toTypeString(val) === "[object Map]";
const isSet = (val) => toTypeString(val) === "[object Set]";
const isDate = (val) => toTypeString(val) === "[object Date]";
const isFunction = (val) => typeof val === "function";
const isString = (val) => typeof val === "string";
const isSymbol = (val) => typeof val === "symbol";
const isObject = (val) => val !== null && typeof val === "object";
const isPromise = (val) => {
  return (isObject(val) || isFunction(val)) && isFunction(val.then) && isFunction(val.catch);
};
const objectToString = Object.prototype.toString;
const toTypeString = (value) => objectToString.call(value);
const toRawType = (value) => {
  return toTypeString(value).slice(8, -1);
};
const isPlainObject$1 = (val) => toTypeString(val) === "[object Object]";
const isIntegerKey = (key) => isString(key) && key !== "NaN" && key[0] !== "-" && "" + parseInt(key, 10) === key;
const isReservedProp = /* @__PURE__ */ makeMap(
  // the leading comma is intentional so empty string "" is also included
  ",key,ref,ref_for,ref_key,onVnodeBeforeMount,onVnodeMounted,onVnodeBeforeUpdate,onVnodeUpdated,onVnodeBeforeUnmount,onVnodeUnmounted"
);
const STRING_CACHE_MAX_SIZE = 1e4;
const cacheStringFunction = (fn) => {
  let cache = /* @__PURE__ */ Object.create(null);
  let size = 0;
  return ((str) => {
    const hit = cache[str];
    if (hit !== void 0) return hit;
    if (++size > STRING_CACHE_MAX_SIZE) {
      cache = /* @__PURE__ */ Object.create(null);
      size = 1;
    }
    return cache[str] = fn(str);
  });
};
const camelizeRE = /-\w/g;
const camelize = /* @__PURE__ */ cacheStringFunction((str) => {
  return str.replace(camelizeRE, (c) => c.slice(1).toUpperCase());
});
const hyphenateRE = /\B([A-Z])/g;
const hyphenate = /* @__PURE__ */ cacheStringFunction(
  (str) => str.replace(hyphenateRE, "-$1").toLowerCase()
);
const capitalize = /* @__PURE__ */ cacheStringFunction((str) => {
  return str.charAt(0).toUpperCase() + str.slice(1);
});
const toHandlerKey = /* @__PURE__ */ cacheStringFunction((str) => {
  const s = str ? `on${capitalize(str)}` : ``;
  return s;
});
const hasChanged = (value, oldValue) => !Object.is(value, oldValue);
const invokeArrayFns = (fns, ...arg) => {
  for (let i = 0; i < fns.length; i++) {
    fns[i](...arg);
  }
};
const def = (obj, key, value, writable = false) => {
  Object.defineProperty(obj, key, {
    configurable: true,
    enumerable: false,
    writable,
    value
  });
};
const looseToNumber = (val) => {
  const n = parseFloat(val);
  return isNaN(n) ? val : n;
};
const toNumber = (val) => {
  const n = isString(val) ? Number(val) : NaN;
  return isNaN(n) ? val : n;
};
let _globalThis;
const getGlobalThis = () => {
  return _globalThis || (_globalThis = typeof globalThis !== "undefined" ? globalThis : typeof self !== "undefined" ? self : typeof window !== "undefined" ? window : typeof global !== "undefined" ? global : {});
};

function normalizeStyle(value) {
  if (isArray$1(value)) {
    const res = {};
    for (let i = 0; i < value.length; i++) {
      const item = value[i];
      const normalized = isString(item) ? parseStringStyle(item) : normalizeStyle(item);
      if (normalized) {
        for (const key in normalized) {
          res[key] = normalized[key];
        }
      }
    }
    return res;
  } else if (isString(value) || isObject(value)) {
    return value;
  }
}
const listDelimiterRE = /;(?![^(]*\))/g;
const propertyDelimiterRE = /:([^]+)/;
const styleCommentRE = /"(?:[^"\\]|\\[^])*"|'(?:[^'\\]|\\[^])*'|\\[^]|\/\*[^]*?\*\//g;
function parseStringStyle(cssText) {
  const ret = {};
  cssText.replace(styleCommentRE, (match) => match.startsWith("/*") ? "" : match).split(listDelimiterRE).forEach((item) => {
    if (item) {
      const tmp = item.split(propertyDelimiterRE);
      tmp.length > 1 && (ret[tmp[0].trim()] = tmp[1].trim());
    }
  });
  return ret;
}
function normalizeClass(value) {
  let res = "";
  if (isString(value)) {
    res = value;
  } else if (isArray$1(value)) {
    for (let i = 0; i < value.length; i++) {
      const normalized = normalizeClass(value[i]);
      if (normalized) {
        res += normalized + " ";
      }
    }
  } else if (isObject(value)) {
    for (const name in value) {
      if (value[name]) {
        res += name + " ";
      }
    }
  }
  return res.trim();
}

const specialBooleanAttrs = `itemscope,allowfullscreen,disablepictureinpicture,disableremoteplayback,formnovalidate,ismap,nomodule,novalidate,playsinline,readonly`;
const isSpecialBooleanAttr = /* @__PURE__ */ makeMap(specialBooleanAttrs);
function includeBooleanAttr(value) {
  return !!value || value === "";
}

function looseCompareArrays(a, b, seen) {
  if (a.length !== b.length) return false;
  let equal = true;
  for (let i = 0; equal && i < a.length; i++) {
    equal = looseEqual(a[i], b[i], seen);
  }
  return equal;
}
function looseCompareCollections(a, b, seen) {
  if (a.size !== b.size) return false;
  const candidates = Array.from(b);
  const matched = new Uint8Array(candidates.length);
  for (const item of a) {
    let index = -1;
    for (let i = 0; i < candidates.length; i++) {
      if (!matched[i] && looseEqual(item, candidates[i], seen)) {
        index = i;
        break;
      }
    }
    if (index < 0) return false;
    matched[index] = 1;
  }
  return true;
}
function looseCompareObjects(a, b, seen) {
  let aValidType = isMap(a);
  let bValidType = isMap(b);
  if (aValidType || bValidType) {
    return aValidType && bValidType ? looseCompareCollections(a, b, seen) : false;
  }
  aValidType = isSet(a);
  bValidType = isSet(b);
  if (aValidType || bValidType) {
    return aValidType && bValidType ? looseCompareCollections(a, b, seen) : false;
  }
  const aKeysCount = Object.keys(a).length;
  const bKeysCount = Object.keys(b).length;
  if (aKeysCount !== bKeysCount) {
    return false;
  }
  for (const key in a) {
    const aHasKey = hasOwn(a, key);
    const bHasKey = hasOwn(b, key);
    if (aHasKey && !bHasKey || !aHasKey && bHasKey || !looseEqual(a[key], b[key], seen)) {
      return false;
    }
  }
  return toComparableString(a) === toComparableString(b);
}
function looseCompareNested(a, b, seen, compare) {
  if (!seen) {
    seen = [/* @__PURE__ */ new Map(), /* @__PURE__ */ new Map()];
  }
  const [seenA, seenB] = seen;
  if (seenA.has(a) || seenB.has(b)) {
    return seenA.get(a) === b && seenB.get(b) === a;
  }
  seenA.set(a, b);
  seenB.set(b, a);
  const equal = compare(a, b, seen);
  seenA.delete(a);
  seenB.delete(b);
  return equal;
}
function looseEqual(a, b, seen) {
  if (a === b) return true;
  let aValidType = isDate(a);
  let bValidType = isDate(b);
  if (aValidType || bValidType) {
    return aValidType && bValidType ? a.getTime() === b.getTime() : false;
  }
  aValidType = isSymbol(a);
  bValidType = isSymbol(b);
  if (aValidType || bValidType) {
    return a === b;
  }
  aValidType = isArray$1(a);
  bValidType = isArray$1(b);
  if (aValidType || bValidType) {
    return aValidType && bValidType ? looseCompareNested(a, b, seen, looseCompareArrays) : false;
  }
  aValidType = isObject(a);
  bValidType = isObject(b);
  if (aValidType || bValidType) {
    if (!aValidType || !bValidType) {
      return false;
    }
    return looseCompareNested(a, b, seen, looseCompareObjects);
  }
  return String(a) === String(b);
}
function looseIndexOf(arr, val) {
  return arr.findIndex((item) => looseEqual(item, val));
}
function toComparableString(value) {
  return Object.getPrototypeOf(value) === null && value[Symbol.toPrimitive] == null && typeof value.toString !== "function" && typeof value.valueOf !== "function" ? toTypeString(value) : String(value);
}

const isRef$1 = (val) => {
  return !!(val && val["__v_isRef"] === true);
};
const toDisplayString = (val) => {
  return isString(val) ? val : val == null ? "" : isArray$1(val) || isObject(val) && (val.toString === objectToString || !isFunction(val.toString)) ? isRef$1(val) ? toDisplayString(val.value) : JSON.stringify(val, replacer, 2) : String(val);
};
const replacer = (_key, val) => {
  if (isRef$1(val)) {
    return replacer(_key, val.value);
  } else if (isMap(val)) {
    return {
      [`Map(${val.size})`]: [...val.entries()].reduce(
        (entries, [key, val2], i) => {
          entries[stringifySymbol(key, i) + " =>"] = val2;
          return entries;
        },
        {}
      )
    };
  } else if (isSet(val)) {
    return {
      [`Set(${val.size})`]: [...val.values()].map((v) => stringifySymbol(v))
    };
  } else if (isSymbol(val)) {
    return stringifySymbol(val);
  } else if (isObject(val) && !isArray$1(val) && !isPlainObject$1(val)) {
    return String(val);
  }
  return val;
};
const stringifySymbol = (v, i = "") => {
  var _a;
  return (
    // Symbol.description in es2019+ so we need to cast here to pass
    // the lib: es2016 check
    isSymbol(v) ? `Symbol(${(_a = v.description) != null ? _a : i})` : v
  );
};

/**
* @vue/reactivity v3.5.47
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/

let activeEffectScope;
class EffectScope {
  // TODO isolatedDeclarations "__v_skip"
  constructor(detached = false) {
    this.detached = detached;
    /**
     * @internal
     */
    this._active = true;
    /**
     * @internal track `on` calls, allow `on` call multiple times
     */
    this._on = 0;
    /**
     * @internal
     */
    this.effects = [];
    /**
     * @internal
     */
    this.cleanups = [];
    this._isPaused = false;
    this._warnOnRun = true;
    this.__v_skip = true;
    if (!detached && activeEffectScope) {
      if (activeEffectScope.active) {
        this.parent = activeEffectScope;
        this.index = (activeEffectScope.scopes || (activeEffectScope.scopes = [])).push(
          this
        ) - 1;
      } else {
        this._active = false;
        this._warnOnRun = false;
      }
    }
  }
  get active() {
    return this._active;
  }
  pause() {
    if (this._active) {
      this._isPaused = true;
      let i, l;
      if (this.scopes) {
        const scopes = this.scopes.slice();
        for (i = 0, l = scopes.length; i < l; i++) {
          scopes[i].pause();
        }
      }
      for (i = 0, l = this.effects.length; i < l; i++) {
        this.effects[i].pause();
      }
    }
  }
  /**
   * Resumes the effect scope, including all child scopes and effects.
   */
  resume() {
    if (this._active) {
      if (this._isPaused) {
        this._isPaused = false;
        let i, l;
        if (this.scopes) {
          const scopes = this.scopes.slice();
          for (i = 0, l = scopes.length; i < l; i++) {
            scopes[i].resume();
          }
        }
        const effects = this.effects.slice();
        for (i = 0, l = effects.length; i < l; i++) {
          effects[i].resume();
        }
      }
    }
  }
  run(fn) {
    if (this._active) {
      const currentEffectScope = activeEffectScope;
      try {
        activeEffectScope = this;
        return fn();
      } finally {
        activeEffectScope = currentEffectScope;
      }
    }
  }
  /**
   * This should only be called on non-detached scopes
   * @internal
   */
  on() {
    if (++this._on === 1) {
      this.prevScope = activeEffectScope;
      activeEffectScope = this;
    }
  }
  /**
   * This should only be called on non-detached scopes
   * @internal
   */
  off() {
    if (this._on > 0 && --this._on === 0) {
      if (activeEffectScope === this) {
        activeEffectScope = this.prevScope;
      } else {
        let current = activeEffectScope;
        while (current) {
          if (current.prevScope === this) {
            current.prevScope = this.prevScope;
            break;
          }
          current = current.prevScope;
        }
      }
      this.prevScope = void 0;
    }
  }
  stop(fromParent) {
    if (this._active) {
      this._active = false;
      let i, l;
      for (i = 0, l = this.effects.length; i < l; i++) {
        this.effects[i].stop();
      }
      this.effects.length = 0;
      for (i = 0, l = this.cleanups.length; i < l; i++) {
        this.cleanups[i]();
      }
      this.cleanups.length = 0;
      if (this.scopes) {
        const scopes = this.scopes.slice();
        for (i = 0, l = scopes.length; i < l; i++) {
          scopes[i].stop(true);
        }
        this.scopes.length = 0;
      }
      if (!this.detached && this.parent && !fromParent) {
        const last = this.parent.scopes.pop();
        if (last && last !== this) {
          this.parent.scopes[this.index] = last;
          last.index = this.index;
        }
      }
      this.parent = void 0;
    }
  }
}
function effectScope(detached) {
  return new EffectScope(detached);
}
function getCurrentScope() {
  return activeEffectScope;
}
function onScopeDispose(fn, failSilently = false) {
  if (activeEffectScope) {
    if (activeEffectScope.active) {
      activeEffectScope.cleanups.push(fn);
    } else {
      fn();
    }
  }
}

let activeSub;
const pausedQueueEffects = /* @__PURE__ */ new WeakSet();
class ReactiveEffect {
  constructor(fn) {
    this.fn = fn;
    /**
     * @internal
     */
    this.deps = void 0;
    /**
     * @internal
     */
    this.depsTail = void 0;
    /**
     * @internal
     */
    this.flags = 1 | 4;
    /**
     * @internal
     */
    this.next = void 0;
    /**
     * @internal
     */
    this.cleanup = void 0;
    this.scheduler = void 0;
    if (activeEffectScope) {
      if (activeEffectScope.active) {
        activeEffectScope.effects.push(this);
      } else {
        this.flags &= -2;
      }
    }
  }
  pause() {
    this.flags |= 64;
  }
  resume() {
    if (this.flags & 64) {
      this.flags &= -65;
      if (pausedQueueEffects.has(this)) {
        pausedQueueEffects.delete(this);
        this.trigger();
      }
    }
  }
  /**
   * @internal
   */
  notify() {
    if (this.flags & 2 && !(this.flags & 32)) {
      return;
    }
    if (!(this.flags & 8)) {
      batch(this);
    }
  }
  run() {
    if (!(this.flags & 1)) {
      return this.fn();
    }
    this.flags |= 2;
    cleanupEffect(this);
    prepareDeps(this);
    const prevEffect = activeSub;
    const prevShouldTrack = shouldTrack;
    activeSub = this;
    shouldTrack = true;
    try {
      return this.fn();
    } finally {
      cleanupDeps(this);
      activeSub = prevEffect;
      shouldTrack = prevShouldTrack;
      this.flags &= -3;
    }
  }
  stop() {
    if (this.flags & 1) {
      for (let link = this.deps; link; link = link.nextDep) {
        removeSub(link);
      }
      this.deps = this.depsTail = void 0;
      cleanupEffect(this);
      this.onStop && this.onStop();
      this.flags &= -2;
    }
  }
  trigger() {
    if (this.flags & 64) {
      pausedQueueEffects.add(this);
    } else if (this.scheduler) {
      this.scheduler();
    } else {
      this.runIfDirty();
    }
  }
  /**
   * @internal
   */
  runIfDirty() {
    if (isDirty(this)) {
      this.run();
    }
  }
  get dirty() {
    return isDirty(this);
  }
}
let batchDepth = 0;
let batchedSub;
let batchedComputed;
function batch(sub, isComputed = false) {
  sub.flags |= 8;
  if (isComputed) {
    sub.next = batchedComputed;
    batchedComputed = sub;
    return;
  }
  sub.next = batchedSub;
  batchedSub = sub;
}
function startBatch() {
  batchDepth++;
}
function endBatch() {
  if (--batchDepth > 0) {
    return;
  }
  if (batchedComputed) {
    let e = batchedComputed;
    batchedComputed = void 0;
    while (e) {
      const next = e.next;
      e.next = void 0;
      e.flags &= -9;
      e = next;
    }
  }
  let error;
  while (batchedSub) {
    let e = batchedSub;
    batchedSub = void 0;
    while (e) {
      const next = e.next;
      e.next = void 0;
      e.flags &= -9;
      if (e.flags & 1) {
        try {
          ;
          e.trigger();
        } catch (err) {
          if (!error) error = err;
        }
      }
      e = next;
    }
  }
  if (error) throw error;
}
function prepareDeps(sub) {
  for (let link = sub.deps; link; link = link.nextDep) {
    link.version = -1;
    link.prevActiveLink = link.dep.activeLink;
    link.dep.activeLink = link;
  }
}
function cleanupDeps(sub) {
  let head;
  let tail = sub.depsTail;
  let link = tail;
  while (link) {
    const prev = link.prevDep;
    if (link.version === -1) {
      if (link === tail) tail = prev;
      removeSub(link);
      removeDep(link);
    } else {
      head = link;
    }
    link.dep.activeLink = link.prevActiveLink;
    link.prevActiveLink = void 0;
    link = prev;
  }
  sub.deps = head;
  sub.depsTail = tail;
}
function isDirty(sub) {
  for (let link = sub.deps; link; link = link.nextDep) {
    if (link.dep.version !== link.version || link.dep.computed && (refreshComputed(link.dep.computed) || link.dep.version !== link.version)) {
      return true;
    }
  }
  if (sub._dirty) {
    return true;
  }
  return false;
}
function refreshComputed(computed) {
  if (computed.flags & 4 && !(computed.flags & 16)) {
    return;
  }
  computed.flags &= -17;
  if (computed.globalVersion === globalVersion) {
    return;
  }
  computed.globalVersion = globalVersion;
  if (!computed.isSSR && computed.flags & 128 && (!computed.deps && !computed._dirty || !isDirty(computed))) {
    return;
  }
  computed.flags |= 2;
  const dep = computed.dep;
  const prevSub = activeSub;
  const prevShouldTrack = shouldTrack;
  activeSub = computed;
  shouldTrack = true;
  try {
    prepareDeps(computed);
    const value = computed.fn(computed._value);
    if (dep.version === 0 || hasChanged(value, computed._value)) {
      computed.flags |= 128;
      computed._value = value;
      dep.version++;
    }
  } catch (err) {
    dep.version++;
    throw err;
  } finally {
    activeSub = prevSub;
    shouldTrack = prevShouldTrack;
    cleanupDeps(computed);
    computed.flags &= -3;
  }
}
function removeSub(link, soft = false) {
  const { dep, prevSub, nextSub } = link;
  if (prevSub) {
    prevSub.nextSub = nextSub;
    link.prevSub = void 0;
  }
  if (nextSub) {
    nextSub.prevSub = prevSub;
    link.nextSub = void 0;
  }
  if (dep.subs === link) {
    dep.subs = prevSub;
    if (!prevSub && dep.computed) {
      dep.computed.flags &= -5;
      for (let l = dep.computed.deps; l; l = l.nextDep) {
        removeSub(l, true);
      }
    }
  }
  if (!soft && !--dep.sc && dep.map) {
    dep.map.delete(dep.key);
  }
}
function removeDep(link) {
  const { prevDep, nextDep } = link;
  if (prevDep) {
    prevDep.nextDep = nextDep;
    link.prevDep = void 0;
  }
  if (nextDep) {
    nextDep.prevDep = prevDep;
    link.nextDep = void 0;
  }
}
let shouldTrack = true;
const trackStack = [];
function pauseTracking() {
  trackStack.push(shouldTrack);
  shouldTrack = false;
}
function resetTracking() {
  const last = trackStack.pop();
  shouldTrack = last === void 0 ? true : last;
}
function cleanupEffect(e) {
  const { cleanup } = e;
  e.cleanup = void 0;
  if (cleanup) {
    const prevSub = activeSub;
    activeSub = void 0;
    try {
      cleanup();
    } finally {
      activeSub = prevSub;
    }
  }
}

let globalVersion = 0;
class Link {
  constructor(sub, dep) {
    this.sub = sub;
    this.dep = dep;
    this.version = dep.version;
    this.nextDep = this.prevDep = this.nextSub = this.prevSub = this.prevActiveLink = void 0;
  }
}
class Dep {
  // TODO isolatedDeclarations "__v_skip"
  constructor(computed) {
    this.computed = computed;
    this.version = 0;
    /**
     * Link between this dep and the current active effect
     */
    this.activeLink = void 0;
    /**
     * Doubly linked list representing the subscribing effects (tail)
     */
    this.subs = void 0;
    /**
     * For object property deps cleanup
     */
    this.map = void 0;
    this.key = void 0;
    /**
     * Subscriber counter
     */
    this.sc = 0;
    /**
     * @internal
     */
    this.__v_skip = true;
  }
  track(debugInfo) {
    if (!activeSub || !shouldTrack || activeSub === this.computed) {
      return;
    }
    let link = this.activeLink;
    if (link === void 0 || link.sub !== activeSub) {
      link = this.activeLink = new Link(activeSub, this);
      if (!activeSub.deps) {
        activeSub.deps = activeSub.depsTail = link;
      } else {
        link.prevDep = activeSub.depsTail;
        activeSub.depsTail.nextDep = link;
        activeSub.depsTail = link;
      }
      addSub(link);
    } else if (link.version === -1) {
      link.version = this.version;
      if (link.nextDep) {
        const next = link.nextDep;
        next.prevDep = link.prevDep;
        if (link.prevDep) {
          link.prevDep.nextDep = next;
        }
        link.prevDep = activeSub.depsTail;
        link.nextDep = void 0;
        activeSub.depsTail.nextDep = link;
        activeSub.depsTail = link;
        if (activeSub.deps === link) {
          activeSub.deps = next;
        }
      }
    }
    return link;
  }
  trigger(debugInfo) {
    this.version++;
    globalVersion++;
    this.notify(debugInfo);
  }
  notify(debugInfo) {
    startBatch();
    try {
      if (!!("production" !== "production")) ;
      for (let link = this.subs; link; link = link.prevSub) {
        if (link.sub.notify()) {
          ;
          link.sub.dep.notify();
        }
      }
    } finally {
      endBatch();
    }
  }
}
function addSub(link) {
  link.dep.sc++;
  if (link.sub.flags & 4) {
    const computed = link.dep.computed;
    if (computed && !link.dep.subs) {
      computed.flags |= 4 | 16;
      for (let l = computed.deps; l; l = l.nextDep) {
        addSub(l);
      }
    }
    const currentTail = link.dep.subs;
    if (currentTail !== link) {
      link.prevSub = currentTail;
      if (currentTail) currentTail.nextSub = link;
    }
    link.dep.subs = link;
  }
}
const targetMap = /* @__PURE__ */ new WeakMap();
const ITERATE_KEY = /* @__PURE__ */ Symbol(
  ""
);
const MAP_KEY_ITERATE_KEY = /* @__PURE__ */ Symbol(
  ""
);
const ARRAY_ITERATE_KEY = /* @__PURE__ */ Symbol(
  ""
);
function track(target, type, key) {
  if (shouldTrack && activeSub) {
    let depsMap = targetMap.get(target);
    if (!depsMap) {
      targetMap.set(target, depsMap = /* @__PURE__ */ new Map());
    }
    let dep = depsMap.get(key);
    if (!dep) {
      depsMap.set(key, dep = new Dep());
      dep.map = depsMap;
      dep.key = key;
    }
    {
      dep.track();
    }
  }
}
function trigger(target, type, key, newValue, oldValue, oldTarget) {
  const depsMap = targetMap.get(target);
  if (!depsMap) {
    globalVersion++;
    return;
  }
  const run = (dep) => {
    if (dep) {
      {
        dep.trigger();
      }
    }
  };
  startBatch();
  if (type === "clear") {
    depsMap.forEach(run);
  } else {
    const targetIsArray = isArray$1(target);
    const isArrayIndex = targetIsArray && isIntegerKey(key);
    if (targetIsArray && key === "length") {
      const newLength = Number(newValue);
      depsMap.forEach((dep, key2) => {
        if (key2 === "length" || key2 === ARRAY_ITERATE_KEY || !isSymbol(key2) && key2 >= newLength) {
          run(dep);
        }
      });
    } else {
      if (key !== void 0 || depsMap.has(void 0)) {
        run(depsMap.get(key));
      }
      if (isArrayIndex) {
        run(depsMap.get(ARRAY_ITERATE_KEY));
      }
      switch (type) {
        case "add":
          if (!targetIsArray) {
            run(depsMap.get(ITERATE_KEY));
            if (isMap(target)) {
              run(depsMap.get(MAP_KEY_ITERATE_KEY));
            }
          } else if (isArrayIndex) {
            run(depsMap.get("length"));
          }
          break;
        case "delete":
          if (!targetIsArray) {
            run(depsMap.get(ITERATE_KEY));
            if (isMap(target)) {
              run(depsMap.get(MAP_KEY_ITERATE_KEY));
            }
          }
          break;
        case "set":
          if (isMap(target)) {
            run(depsMap.get(ITERATE_KEY));
          }
          break;
      }
    }
  }
  endBatch();
}
function getDepFromReactive(object, key) {
  const depMap = targetMap.get(object);
  return depMap && depMap.get(key);
}

function reactiveReadArray(array) {
  const raw = toRaw(array);
  if (raw === array) return raw;
  track(raw, "iterate", ARRAY_ITERATE_KEY);
  if (isShallow(array)) return raw;
  if (!isReadonly(array)) return raw.map(toReactive);
  return isReactive(array) ? raw.map((item) => toReadonly(toReactive(item))) : raw.map(toReadonly);
}
function shallowReadArray(arr) {
  track(arr = toRaw(arr), "iterate", ARRAY_ITERATE_KEY);
  return arr;
}
const toReadonlyReactive = (item) => toReadonly(toReactive(item));
function getWrapper(target) {
  if (isReadonly(target)) {
    return isReactive(target) ? toReadonlyReactive : toReadonly;
  }
  return toReactive;
}
const arrayInstrumentations = {
  __proto__: null,
  [Symbol.iterator]() {
    return iterator(this, Symbol.iterator, getWrapper(this));
  },
  concat(...args) {
    return reactiveReadArray(this).concat(
      ...args.map((x) => isArray$1(x) ? reactiveReadArray(x) : x)
    );
  },
  entries() {
    const wrap = getWrapper(this);
    return iterator(this, "entries", (value) => {
      value[1] = wrap(value[1]);
      return value;
    });
  },
  every(fn, thisArg) {
    return apply(this, "every", fn, thisArg, void 0, arguments);
  },
  filter(fn, thisArg) {
    return apply(
      this,
      "filter",
      fn,
      thisArg,
      (v) => v.map(getWrapper(this)),
      arguments
    );
  },
  find(fn, thisArg) {
    return apply(
      this,
      "find",
      fn,
      thisArg,
      // only the found item is wrapped, so read the flags only then
      (item) => getWrapper(this)(item),
      arguments
    );
  },
  findIndex(fn, thisArg) {
    return apply(this, "findIndex", fn, thisArg, void 0, arguments);
  },
  findLast(fn, thisArg) {
    return apply(
      this,
      "findLast",
      fn,
      thisArg,
      // only the found item is wrapped, so read the flags only then
      (item) => getWrapper(this)(item),
      arguments
    );
  },
  findLastIndex(fn, thisArg) {
    return apply(this, "findLastIndex", fn, thisArg, void 0, arguments);
  },
  // flat, flatMap could benefit from ARRAY_ITERATE but are not straight-forward to implement
  forEach(fn, thisArg) {
    return apply(this, "forEach", fn, thisArg, void 0, arguments);
  },
  includes(...args) {
    return searchProxy(this, "includes", args);
  },
  indexOf(...args) {
    return searchProxy(this, "indexOf", args);
  },
  join(separator) {
    return reactiveReadArray(this).join(separator);
  },
  // keys() iterator only reads `length`, no optimization required
  lastIndexOf(...args) {
    return searchProxy(this, "lastIndexOf", args);
  },
  map(fn, thisArg) {
    return apply(this, "map", fn, thisArg, void 0, arguments);
  },
  pop() {
    return noTracking(this, "pop");
  },
  push(...args) {
    return noTracking(this, "push", args);
  },
  reduce(fn, ...args) {
    return reduce(this, "reduce", fn, args);
  },
  reduceRight(fn, ...args) {
    return reduce(this, "reduceRight", fn, args);
  },
  shift() {
    return noTracking(this, "shift");
  },
  // slice could use ARRAY_ITERATE but also seems to beg for range tracking
  some(fn, thisArg) {
    return apply(this, "some", fn, thisArg, void 0, arguments);
  },
  splice(...args) {
    return noTracking(this, "splice", args);
  },
  toReversed() {
    return reactiveReadArray(this).toReversed();
  },
  toSorted(comparer) {
    return reactiveReadArray(this).toSorted(comparer);
  },
  toSpliced(...args) {
    return reactiveReadArray(this).toSpliced(...args);
  },
  unshift(...args) {
    return noTracking(this, "unshift", args);
  },
  values() {
    return iterator(this, "values", getWrapper(this));
  }
};
function iterator(self, method, wrapValue) {
  const arr = shallowReadArray(self);
  const methodFn = arr[method];
  const iter = methodFn.call(arr);
  if (arr !== self && !isShallow(self)) {
    if (iter[Symbol.toStringTag] === "Array Iterator") {
      const wrapped = Object.create(Object.getPrototypeOf(iter));
      wrapped.next = () => wrapResult(iter.next(), wrapValue);
      if (methodFn !== arrayProto[method]) {
        Object.defineProperties(wrapped, {
          return: {
            get() {
              const fn = iter.return;
              return typeof fn === "function" ? fn.bind(iter) : fn;
            }
          },
          throw: {
            get() {
              const fn = iter.throw;
              return typeof fn === "function" ? fn.bind(iter) : fn;
            }
          }
        });
      }
      return wrapped;
    }
    iter._next = iter.next;
    iter.next = () => wrapResult(iter._next(), wrapValue);
  }
  return iter;
}
function wrapResult(result, wrapValue) {
  if (!result.done) {
    result.value = wrapValue(result.value);
  }
  return result;
}
const arrayProto = Array.prototype;
function apply(self, method, fn, thisArg, wrappedRetFn, args) {
  const arr = shallowReadArray(self);
  const needsWrap = arr !== self && !isShallow(self);
  const methodFn = arr[method];
  if (methodFn !== arrayProto[method]) {
    const result2 = methodFn.apply(self, args);
    return needsWrap ? toReactive(result2) : result2;
  }
  let wrappedFn = fn;
  if (arr !== self) {
    if (needsWrap) {
      const wrap = getWrapper(self);
      wrappedFn = function(item, index) {
        return fn.call(this, wrap(item), index, self);
      };
    } else if (fn.length > 2) {
      wrappedFn = function(item, index) {
        return fn.call(this, item, index, self);
      };
    }
  }
  const result = methodFn.call(arr, wrappedFn, thisArg);
  return needsWrap && wrappedRetFn ? wrappedRetFn(result) : result;
}
function reduce(self, method, fn, args) {
  const arr = shallowReadArray(self);
  const needsWrap = arr !== self && !isShallow(self);
  let wrappedFn = fn;
  let wrapInitialAccumulator = false;
  if (arr !== self) {
    if (needsWrap) {
      const wrap = getWrapper(self);
      wrapInitialAccumulator = args.length === 0;
      wrappedFn = function(acc, item, index) {
        if (wrapInitialAccumulator) {
          wrapInitialAccumulator = false;
          acc = wrap(acc);
        }
        return fn.call(this, acc, wrap(item), index, self);
      };
    } else if (fn.length > 3) {
      wrappedFn = function(acc, item, index) {
        return fn.call(this, acc, item, index, self);
      };
    }
  }
  const result = arr[method](wrappedFn, ...args);
  return wrapInitialAccumulator ? getWrapper(self)(result) : result;
}
function searchProxy(self, method, args) {
  const arr = toRaw(self);
  track(arr, "iterate", ARRAY_ITERATE_KEY);
  const res = arr[method](...args);
  if ((res === -1 || res === false) && isProxy(args[0])) {
    args[0] = toRaw(args[0]);
    return arr[method](...args);
  }
  return res;
}
function noTracking(self, method, args = []) {
  pauseTracking();
  startBatch();
  const res = toRaw(self)[method].apply(self, args);
  endBatch();
  resetTracking();
  return res;
}

const isNonTrackableKeys = /* @__PURE__ */ makeMap(`__proto__,__v_isRef,__isVue`);
const builtInSymbols = /* @__PURE__ */ new Set(
  /* @__PURE__ */ Object.getOwnPropertyNames(Symbol).filter((key) => key !== "arguments" && key !== "caller").map((key) => Symbol[key]).filter(isSymbol)
);
function hasOwnProperty(key) {
  if (!isSymbol(key)) key = String(key);
  const obj = toRaw(this);
  track(obj, "has", key);
  return obj.hasOwnProperty(key);
}
class BaseReactiveHandler {
  constructor(_isReadonly = false, _isShallow = false) {
    this._isReadonly = _isReadonly;
    this._isShallow = _isShallow;
  }
  get(target, key, receiver) {
    if (key === "__v_skip") return target["__v_skip"];
    const isReadonly2 = this._isReadonly, isShallow2 = this._isShallow;
    if (key === "__v_isReactive") {
      return !isReadonly2;
    } else if (key === "__v_isReadonly") {
      return isReadonly2;
    } else if (key === "__v_isShallow") {
      return isShallow2;
    } else if (key === "__v_raw") {
      if (receiver === (isReadonly2 ? isShallow2 ? shallowReadonlyMap : readonlyMap : isShallow2 ? shallowReactiveMap : reactiveMap).get(target) || // receiver is not the reactive proxy, but has the same prototype
      // this means the receiver is a user proxy of the reactive proxy
      Object.getPrototypeOf(target) === Object.getPrototypeOf(receiver)) {
        return target;
      }
      return;
    }
    const targetIsArray = isArray$1(target);
    if (!isReadonly2) {
      let fn;
      if (targetIsArray && (fn = arrayInstrumentations[key])) {
        return fn;
      }
      if (key === "hasOwnProperty") {
        return hasOwnProperty;
      }
    }
    const res = Reflect.get(
      target,
      key,
      // if this is a proxy wrapping a ref, return methods using the raw ref
      // as receiver so that we don't have to call `toRaw` on the ref in all
      // its class methods
      isRef(target) ? target : receiver
    );
    if (isSymbol(key) ? builtInSymbols.has(key) : isNonTrackableKeys(key)) {
      return res;
    }
    if (!isReadonly2) {
      track(target, "get", key);
    }
    if (isShallow2) {
      return res;
    }
    if (isRef(res)) {
      const value = targetIsArray && isIntegerKey(key) ? res : res.value;
      return isReadonly2 && isObject(value) ? readonly(value) : value;
    }
    if (isObject(res)) {
      return isReadonly2 ? readonly(res) : reactive(res);
    }
    return res;
  }
}
class MutableReactiveHandler extends BaseReactiveHandler {
  constructor(isShallow2 = false) {
    super(false, isShallow2);
  }
  set(target, key, value, receiver) {
    let oldValue = target[key];
    const isArrayWithIntegerKey = isArray$1(target) && isIntegerKey(key);
    if (!this._isShallow) {
      const isOldValueReadonly = isReadonly(oldValue);
      if (!isShallow(value) && !isReadonly(value)) {
        oldValue = toRaw(oldValue);
        value = toRaw(value);
      }
      if (!isArrayWithIntegerKey && isRef(oldValue) && !isRef(value)) {
        if (isOldValueReadonly) {
          return true;
        } else {
          oldValue.value = value;
          return true;
        }
      }
    }
    const hadKey = isArrayWithIntegerKey ? Number(key) < target.length : hasOwn(target, key);
    const result = Reflect.set(
      target,
      key,
      value,
      isRef(target) ? target : receiver
    );
    if (target === toRaw(receiver) && result) {
      if (!hadKey) {
        trigger(target, "add", key, value);
      } else if (hasChanged(value, oldValue)) {
        trigger(target, "set", key, value);
      }
    }
    return result;
  }
  deleteProperty(target, key) {
    const hadKey = hasOwn(target, key);
    target[key];
    const result = Reflect.deleteProperty(target, key);
    if (result && hadKey) {
      trigger(target, "delete", key, void 0);
    }
    return result;
  }
  has(target, key) {
    const result = Reflect.has(target, key);
    if (!isSymbol(key) || !builtInSymbols.has(key)) {
      track(target, "has", key);
    }
    return result;
  }
  ownKeys(target) {
    track(
      target,
      "iterate",
      isArray$1(target) ? "length" : ITERATE_KEY
    );
    return Reflect.ownKeys(target);
  }
}
class ReadonlyReactiveHandler extends BaseReactiveHandler {
  constructor(isShallow2 = false) {
    super(true, isShallow2);
  }
  set(target, key) {
    return true;
  }
  deleteProperty(target, key) {
    return true;
  }
}
const mutableHandlers = /* @__PURE__ */ new MutableReactiveHandler();
const readonlyHandlers = /* @__PURE__ */ new ReadonlyReactiveHandler();
const shallowReactiveHandlers = /* @__PURE__ */ new MutableReactiveHandler(true);
const shallowReadonlyHandlers = /* @__PURE__ */ new ReadonlyReactiveHandler(true);

const toShallow = (value) => value;
const getProto = (v) => Reflect.getPrototypeOf(v);
function createIterableMethod(method, isReadonly2, isShallow2) {
  return function(...args) {
    const target = this["__v_raw"];
    const rawTarget = toRaw(target);
    const targetIsMap = isMap(rawTarget);
    const isPair = method === "entries" || method === Symbol.iterator && targetIsMap;
    const isKeyOnly = method === "keys" && targetIsMap;
    const innerIterator = target[method](...args);
    const wrap = isShallow2 ? toShallow : isReadonly2 ? toReadonly : toReactive;
    !isReadonly2 && track(
      rawTarget,
      "iterate",
      isKeyOnly ? MAP_KEY_ITERATE_KEY : ITERATE_KEY
    );
    return extend(
      // inheriting all iterator properties
      Object.create(innerIterator),
      {
        // iterator protocol
        next() {
          const { value, done } = innerIterator.next();
          return done ? { value, done } : {
            value: isPair ? [wrap(value[0]), wrap(value[1])] : wrap(value),
            done
          };
        }
      }
    );
  };
}
function createReadonlyMethod(type) {
  return function(...args) {
    return type === "delete" ? false : type === "clear" ? void 0 : this;
  };
}
function createInstrumentations(readonly, shallow) {
  const instrumentations = {
    get(key) {
      const target = this["__v_raw"];
      const rawTarget = toRaw(target);
      const rawKey = toRaw(key);
      if (!readonly) {
        if (hasChanged(key, rawKey)) {
          track(rawTarget, "get", key);
        }
        track(rawTarget, "get", rawKey);
      }
      const { has } = getProto(rawTarget);
      const wrap = shallow ? toShallow : readonly ? toReadonly : toReactive;
      if (has.call(rawTarget, key)) {
        return wrap(target.get(key));
      } else if (has.call(rawTarget, rawKey)) {
        return wrap(target.get(rawKey));
      } else if (target !== rawTarget) {
        target.get(key);
      }
    },
    get size() {
      const target = this["__v_raw"];
      !readonly && track(toRaw(target), "iterate", ITERATE_KEY);
      return target.size;
    },
    has(key) {
      const target = this["__v_raw"];
      const rawTarget = toRaw(target);
      const rawKey = toRaw(key);
      if (!readonly) {
        if (hasChanged(key, rawKey)) {
          track(rawTarget, "has", key);
        }
        track(rawTarget, "has", rawKey);
      }
      return key === rawKey ? target.has(key) : target.has(key) || target.has(rawKey);
    },
    forEach(callback, thisArg) {
      const observed = this;
      const target = observed["__v_raw"];
      const rawTarget = toRaw(target);
      const wrap = shallow ? toShallow : readonly ? toReadonly : toReactive;
      !readonly && track(rawTarget, "iterate", ITERATE_KEY);
      return target.forEach((value, key) => {
        return callback.call(thisArg, wrap(value), wrap(key), observed);
      });
    }
  };
  extend(
    instrumentations,
    readonly ? {
      add: createReadonlyMethod("add"),
      set: createReadonlyMethod("set"),
      delete: createReadonlyMethod("delete"),
      clear: createReadonlyMethod("clear")
    } : {
      add(value) {
        const target = toRaw(this);
        const proto = getProto(target);
        const rawValue = toRaw(value);
        const valueToAdd = !shallow && !isShallow(value) && !isReadonly(value) ? rawValue : value;
        const hadKey = proto.has.call(target, valueToAdd) || hasChanged(value, valueToAdd) && proto.has.call(target, value) || hasChanged(rawValue, valueToAdd) && proto.has.call(target, rawValue);
        if (!hadKey) {
          target.add(valueToAdd);
          trigger(target, "add", valueToAdd, valueToAdd);
        }
        return this;
      },
      set(key, value) {
        if (!shallow && !isShallow(value) && !isReadonly(value)) {
          value = toRaw(value);
        }
        const target = toRaw(this);
        const { has, get } = getProto(target);
        let hadKey = has.call(target, key);
        if (!hadKey) {
          key = toRaw(key);
          hadKey = has.call(target, key);
        }
        const oldValue = get.call(target, key);
        target.set(key, value);
        if (!hadKey) {
          trigger(target, "add", key, value);
        } else if (hasChanged(value, oldValue)) {
          trigger(target, "set", key, value);
        }
        return this;
      },
      delete(key) {
        const target = toRaw(this);
        const { has, get } = getProto(target);
        let hadKey = has.call(target, key);
        if (!hadKey) {
          key = toRaw(key);
          hadKey = has.call(target, key);
        }
        get ? get.call(target, key) : void 0;
        const result = target.delete(key);
        if (hadKey) {
          trigger(target, "delete", key, void 0);
        }
        return result;
      },
      clear() {
        const target = toRaw(this);
        const hadItems = target.size !== 0;
        const result = target.clear();
        if (hadItems) {
          trigger(
            target,
            "clear",
            void 0,
            void 0);
        }
        return result;
      }
    }
  );
  const iteratorMethods = [
    "keys",
    "values",
    "entries",
    Symbol.iterator
  ];
  iteratorMethods.forEach((method) => {
    instrumentations[method] = createIterableMethod(method, readonly, shallow);
  });
  return instrumentations;
}
function createInstrumentationGetter(isReadonly2, shallow) {
  const instrumentations = createInstrumentations(isReadonly2, shallow);
  return (target, key, receiver) => {
    if (key === "__v_isReactive") {
      return !isReadonly2;
    } else if (key === "__v_isReadonly") {
      return isReadonly2;
    } else if (key === "__v_isShallow") {
      return shallow;
    } else if (key === "__v_raw") {
      return target;
    }
    return Reflect.get(
      hasOwn(instrumentations, key) && key in target ? instrumentations : target,
      key,
      receiver
    );
  };
}
const mutableCollectionHandlers = {
  get: /* @__PURE__ */ createInstrumentationGetter(false, false)
};
const shallowCollectionHandlers = {
  get: /* @__PURE__ */ createInstrumentationGetter(false, true)
};
const readonlyCollectionHandlers = {
  get: /* @__PURE__ */ createInstrumentationGetter(true, false)
};
const shallowReadonlyCollectionHandlers = {
  get: /* @__PURE__ */ createInstrumentationGetter(true, true)
};

const reactiveMap = /* @__PURE__ */ new WeakMap();
const shallowReactiveMap = /* @__PURE__ */ new WeakMap();
const readonlyMap = /* @__PURE__ */ new WeakMap();
const shallowReadonlyMap = /* @__PURE__ */ new WeakMap();
function targetTypeMap(rawType) {
  switch (rawType) {
    case "Object":
    case "Array":
      return 1 /* COMMON */;
    case "Map":
    case "Set":
    case "WeakMap":
    case "WeakSet":
      return 2 /* COLLECTION */;
    default:
      return 0 /* INVALID */;
  }
}
// @__NO_SIDE_EFFECTS__
function reactive(target) {
  if (/* @__PURE__ */ isReadonly(target)) {
    return target;
  }
  return createReactiveObject(
    target,
    false,
    mutableHandlers,
    mutableCollectionHandlers,
    reactiveMap
  );
}
// @__NO_SIDE_EFFECTS__
function shallowReactive(target) {
  return createReactiveObject(
    target,
    false,
    shallowReactiveHandlers,
    shallowCollectionHandlers,
    shallowReactiveMap
  );
}
// @__NO_SIDE_EFFECTS__
function readonly(target) {
  return createReactiveObject(
    target,
    true,
    readonlyHandlers,
    readonlyCollectionHandlers,
    readonlyMap
  );
}
// @__NO_SIDE_EFFECTS__
function shallowReadonly(target) {
  return createReactiveObject(
    target,
    true,
    shallowReadonlyHandlers,
    shallowReadonlyCollectionHandlers,
    shallowReadonlyMap
  );
}
function createReactiveObject(target, isReadonly2, baseHandlers, collectionHandlers, proxyMap) {
  if (!isObject(target)) {
    return target;
  }
  if (target["__v_raw"] && !(isReadonly2 && target["__v_isReactive"])) {
    return target;
  }
  if (target["__v_skip"] || !Object.isExtensible(target)) {
    return target;
  }
  const existingProxy = proxyMap.get(target);
  if (existingProxy) {
    return existingProxy;
  }
  const targetType = targetTypeMap(toRawType(target));
  if (targetType === 0 /* INVALID */) {
    return target;
  }
  const proxy = new Proxy(
    target,
    targetType === 2 /* COLLECTION */ ? collectionHandlers : baseHandlers
  );
  proxyMap.set(target, proxy);
  return proxy;
}
// @__NO_SIDE_EFFECTS__
function isReactive(value) {
  if (/* @__PURE__ */ isReadonly(value)) {
    return /* @__PURE__ */ isReactive(value["__v_raw"]);
  }
  return !!(value && value["__v_isReactive"]);
}
// @__NO_SIDE_EFFECTS__
function isReadonly(value) {
  return !!(value && value["__v_isReadonly"]);
}
// @__NO_SIDE_EFFECTS__
function isShallow(value) {
  return !!(value && value["__v_isShallow"]);
}
// @__NO_SIDE_EFFECTS__
function isProxy(value) {
  return value ? !!value["__v_raw"] : false;
}
// @__NO_SIDE_EFFECTS__
function toRaw(observed) {
  const raw = observed && observed["__v_raw"];
  return raw ? /* @__PURE__ */ toRaw(raw) : observed;
}
function markRaw(value) {
  if (!hasOwn(value, "__v_skip") && Object.isExtensible(value)) {
    def(value, "__v_skip", true);
  }
  return value;
}
const toReactive = (value) => isObject(value) ? /* @__PURE__ */ reactive(value) : value;
const toReadonly = (value) => isObject(value) ? /* @__PURE__ */ readonly(value) : value;

// @__NO_SIDE_EFFECTS__
function isRef(r) {
  return r ? r["__v_isRef"] === true : false;
}
// @__NO_SIDE_EFFECTS__
function ref(value) {
  return createRef(value, false);
}
// @__NO_SIDE_EFFECTS__
function shallowRef(value) {
  return createRef(value, true);
}
function createRef(rawValue, shallow) {
  if (/* @__PURE__ */ isRef(rawValue)) {
    return rawValue;
  }
  return new RefImpl(rawValue, shallow);
}
class RefImpl {
  constructor(value, isShallow2) {
    this.dep = new Dep();
    this["__v_isRef"] = true;
    this["__v_isShallow"] = false;
    this._rawValue = isShallow2 ? value : toRaw(value);
    this._value = isShallow2 ? value : toReactive(value);
    this["__v_isShallow"] = isShallow2;
  }
  get value() {
    {
      this.dep.track();
    }
    return this._value;
  }
  set value(newValue) {
    const oldValue = this._rawValue;
    const useDirectValue = this["__v_isShallow"] || isShallow(newValue) || isReadonly(newValue);
    newValue = useDirectValue ? newValue : toRaw(newValue);
    if (hasChanged(newValue, oldValue)) {
      this._rawValue = newValue;
      this._value = useDirectValue ? newValue : toReactive(newValue);
      {
        this.dep.trigger();
      }
    }
  }
}
function unref(ref2) {
  return /* @__PURE__ */ isRef(ref2) ? ref2.value : ref2;
}
const shallowUnwrapHandlers = {
  get: (target, key, receiver) => key === "__v_raw" ? target : unref(Reflect.get(target, key, receiver)),
  set: (target, key, value, receiver) => {
    const oldValue = target[key];
    if (/* @__PURE__ */ isRef(oldValue) && !/* @__PURE__ */ isRef(value)) {
      oldValue.value = value;
      return true;
    } else {
      return Reflect.set(target, key, value, receiver);
    }
  }
};
function proxyRefs(objectWithRefs) {
  return isReactive(objectWithRefs) ? objectWithRefs : new Proxy(objectWithRefs, shallowUnwrapHandlers);
}
// @__NO_SIDE_EFFECTS__
function toRefs(object) {
  const ret = isArray$1(object) ? new Array(object.length) : {};
  for (const key in object) {
    ret[key] = propertyToRef(object, key);
  }
  return ret;
}
class ObjectRefImpl {
  constructor(_object, key, _defaultValue) {
    this._object = _object;
    this._defaultValue = _defaultValue;
    this["__v_isRef"] = true;
    this._value = void 0;
    this._key = isSymbol(key) ? key : String(key);
    this._raw = toRaw(_object);
    let shallow = true;
    let obj = _object;
    if (!isArray$1(_object) || isSymbol(this._key) || !isIntegerKey(this._key)) {
      do {
        shallow = !isProxy(obj) || isShallow(obj);
      } while (shallow && (obj = obj["__v_raw"]));
    }
    this._shallow = shallow;
  }
  get value() {
    let val = this._object[this._key];
    if (this._shallow) {
      val = unref(val);
    }
    return this._value = val === void 0 ? this._defaultValue : val;
  }
  set value(newVal) {
    if (this._shallow && /* @__PURE__ */ isRef(this._raw[this._key])) {
      const nestedRef = this._object[this._key];
      if (/* @__PURE__ */ isRef(nestedRef)) {
        nestedRef.value = newVal;
        return;
      }
    }
    this._object[this._key] = newVal;
  }
  get dep() {
    return getDepFromReactive(this._raw, this._key);
  }
}
function propertyToRef(source, key, defaultValue) {
  return new ObjectRefImpl(source, key, defaultValue);
}

class ComputedRefImpl {
  constructor(fn, setter, isSSR) {
    this.fn = fn;
    this.setter = setter;
    /**
     * @internal
     */
    this._value = void 0;
    /**
     * @internal
     */
    this.dep = new Dep(this);
    /**
     * @internal
     */
    this.__v_isRef = true;
    // TODO isolatedDeclarations "__v_isReadonly"
    // A computed is also a subscriber that tracks other deps
    /**
     * @internal
     */
    this.deps = void 0;
    /**
     * @internal
     */
    this.depsTail = void 0;
    /**
     * @internal
     */
    this.flags = 16;
    /**
     * @internal
     */
    this.globalVersion = globalVersion - 1;
    /**
     * @internal
     */
    this.next = void 0;
    // for backwards compat
    this.effect = this;
    this["__v_isReadonly"] = !setter;
    this.isSSR = isSSR;
  }
  /**
   * @internal
   */
  notify() {
    this.flags |= 16;
    if (!(this.flags & 8) && // avoid infinite self recursion
    activeSub !== this) {
      batch(this, true);
      return true;
    }
  }
  get value() {
    const link = this.dep.track();
    refreshComputed(this);
    if (link) {
      link.version = this.dep.version;
    }
    return this._value;
  }
  set value(newValue) {
    if (this.setter) {
      this.setter(newValue);
    }
  }
}
// @__NO_SIDE_EFFECTS__
function computed$1(getterOrOptions, debugOptions, isSSR = false) {
  let getter;
  let setter;
  if (isFunction(getterOrOptions)) {
    getter = getterOrOptions;
  } else {
    getter = getterOrOptions.get;
    setter = getterOrOptions.set;
  }
  const cRef = new ComputedRefImpl(getter, setter, isSSR);
  return cRef;
}
const INITIAL_WATCHER_VALUE = {};
const cleanupMap = /* @__PURE__ */ new WeakMap();
let activeWatcher = void 0;
function onWatcherCleanup(cleanupFn, failSilently = false, owner = activeWatcher) {
  if (owner) {
    let cleanups = cleanupMap.get(owner);
    if (!cleanups) cleanupMap.set(owner, cleanups = []);
    cleanups.push(cleanupFn);
  }
}
function watch$1(source, cb, options = EMPTY_OBJ) {
  const { immediate, deep, once, scheduler, augmentJob, call, onStop } = options;
  const reactiveGetter = (source2) => {
    if (deep) return source2;
    if (isShallow(source2) || deep === false || deep === 0)
      return traverse(source2, 1);
    return traverse(source2);
  };
  let effect;
  let getter;
  let cleanup;
  let boundCleanup;
  let forceTrigger = false;
  let isMultiSource = false;
  if (isRef(source)) {
    getter = () => source.value;
    forceTrigger = isShallow(source);
  } else if (isReactive(source)) {
    getter = () => reactiveGetter(source);
    forceTrigger = true;
  } else if (isArray$1(source)) {
    isMultiSource = true;
    forceTrigger = source.some((s) => isReactive(s) || isShallow(s));
    getter = () => source.map((s) => {
      if (isRef(s)) {
        return s.value;
      } else if (isReactive(s)) {
        return reactiveGetter(s);
      } else if (isFunction(s)) {
        return call ? call(s, 2) : s();
      } else ;
    });
  } else if (isFunction(source)) {
    if (cb) {
      getter = call ? () => call(source, 2) : source;
    } else {
      getter = () => {
        if (cleanup) {
          pauseTracking();
          try {
            cleanup();
          } finally {
            resetTracking();
          }
        }
        const currentEffect = activeWatcher;
        activeWatcher = effect;
        try {
          return call ? call(source, 3, [boundCleanup]) : source(boundCleanup);
        } finally {
          activeWatcher = currentEffect;
        }
      };
    }
  } else {
    getter = NOOP;
  }
  if (cb && deep) {
    const baseGetter = getter;
    const depth = deep === true ? Infinity : deep;
    getter = () => traverse(baseGetter(), isMultiSource ? depth + 1 : depth);
  }
  const scope = getCurrentScope();
  const watchHandle = () => {
    effect.stop();
    if (scope && scope.active) {
      remove(scope.effects, effect);
    }
  };
  let onceCallbackInvoked = false;
  if (once && cb) {
    const _cb = cb;
    cb = (...args) => {
      onceCallbackInvoked = true;
      try {
        return _cb(...args);
      } finally {
        watchHandle();
      }
    };
  }
  let oldValue = isMultiSource ? new Array(source.length).fill(INITIAL_WATCHER_VALUE) : INITIAL_WATCHER_VALUE;
  const job = (immediateFirstRun) => {
    if (onceCallbackInvoked || !(effect.flags & 1) || !effect.dirty && !immediateFirstRun) {
      return;
    }
    if (cb) {
      const newValue = effect.run();
      if (immediateFirstRun || deep || forceTrigger || (isMultiSource ? newValue.some((v, i) => hasChanged(v, oldValue[i])) : hasChanged(newValue, oldValue))) {
        const currentWatcher = activeWatcher;
        pauseTracking();
        try {
          if (cleanup) {
            cleanup();
          }
          activeWatcher = effect;
          const args = [
            newValue,
            // pass undefined as the old value when it's changed for the first time
            oldValue === INITIAL_WATCHER_VALUE ? void 0 : isMultiSource && oldValue[0] === INITIAL_WATCHER_VALUE ? [] : oldValue,
            boundCleanup
          ];
          oldValue = newValue;
          call ? call(cb, 3, args) : (
            // @ts-expect-error
            cb(...args)
          );
        } finally {
          activeWatcher = currentWatcher;
          resetTracking();
        }
      }
    } else {
      effect.run();
    }
  };
  if (augmentJob) {
    augmentJob(job);
  }
  effect = new ReactiveEffect(getter);
  effect.scheduler = scheduler ? () => scheduler(job, false) : job;
  boundCleanup = (fn) => onWatcherCleanup(fn, false, effect);
  cleanup = effect.onStop = () => {
    const cleanups = cleanupMap.get(effect);
    if (cleanups) {
      if (call) {
        call(cleanups, 4);
      } else {
        for (const cleanup2 of cleanups) cleanup2();
      }
      cleanupMap.delete(effect);
    }
  };
  if (onStop) {
    effect.onStop = () => {
      cleanup();
      onStop();
    };
  }
  if (cb) {
    if (immediate) {
      job(true);
    } else {
      oldValue = effect.run();
    }
  } else if (scheduler) {
    scheduler(job.bind(null, true), true);
  } else {
    effect.run();
  }
  watchHandle.pause = effect.pause.bind(effect);
  watchHandle.resume = effect.resume.bind(effect);
  watchHandle.stop = watchHandle;
  return watchHandle;
}
function traverse(value, depth = Infinity, seen) {
  if (depth <= 0 || !isObject(value) || value["__v_skip"]) {
    return value;
  }
  seen = seen || /* @__PURE__ */ new Map();
  if ((seen.get(value) || 0) >= depth) {
    return value;
  }
  seen.set(value, depth);
  depth--;
  if (isRef(value)) {
    traverse(value.value, depth, seen);
  } else if (isArray$1(value)) {
    if (isReactive(value) && !isReadonly(value) && !isShallow(value)) {
      const raw = toRaw(value);
      track(raw, "iterate", ARRAY_ITERATE_KEY);
      for (let i = 0; i < raw.length; i++) {
        const item = raw[i];
        traverse(isRef(item) ? item : toReactive(item), depth, seen);
      }
    } else {
      for (let i = 0; i < value.length; i++) {
        traverse(value[i], depth, seen);
      }
    }
  } else if (isSet(value) || isMap(value)) {
    value.forEach((v) => {
      traverse(v, depth, seen);
    });
  } else if (isPlainObject$1(value)) {
    for (const key in value) {
      traverse(value[key], depth, seen);
    }
    const raw = toRaw(value);
    for (const key of Object.getOwnPropertySymbols(raw)) {
      if (Object.prototype.propertyIsEnumerable.call(raw, key)) {
        traverse(value[key], depth, seen);
      }
    }
  }
  return value;
}

/**
* @vue/runtime-core v3.5.47
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/

const stack = [];
let isWarning = false;
function warn$1(msg, ...args) {
  if (isWarning) return;
  isWarning = true;
  pauseTracking();
  const instance = stack.length ? stack[stack.length - 1].component : null;
  const appWarnHandler = instance && instance.appContext.config.warnHandler;
  const trace = getComponentTrace();
  if (appWarnHandler) {
    callWithErrorHandling(
      appWarnHandler,
      instance,
      11,
      [
        // eslint-disable-next-line no-restricted-syntax
        msg + args.map((a) => {
          var _a, _b;
          return (_b = (_a = a.toString) == null ? void 0 : _a.call(a)) != null ? _b : JSON.stringify(a);
        }).join(""),
        instance && instance.proxy,
        trace.map(
          ({ vnode }) => `at <${formatComponentName(instance, vnode.type)}>`
        ).join("\n"),
        trace
      ]
    );
  } else {
    const warnArgs = [`[Vue warn]: ${msg}`, ...args];
    if (trace.length && // avoid spamming console during tests
    true) {
      warnArgs.push(`
`, ...formatTrace(trace));
    }
    console.warn(...warnArgs);
  }
  resetTracking();
  isWarning = false;
}
function getComponentTrace() {
  let currentVNode = stack[stack.length - 1];
  if (!currentVNode) {
    return [];
  }
  const normalizedStack = [];
  while (currentVNode) {
    const last = normalizedStack[0];
    if (last && last.vnode === currentVNode) {
      last.recurseCount++;
    } else {
      normalizedStack.push({
        vnode: currentVNode,
        recurseCount: 0
      });
    }
    const parentInstance = currentVNode.component && currentVNode.component.parent;
    currentVNode = parentInstance && parentInstance.vnode;
  }
  return normalizedStack;
}
function formatTrace(trace) {
  const logs = [];
  trace.forEach((entry, i) => {
    logs.push(...i === 0 ? [] : [`
`], ...formatTraceEntry(entry));
  });
  return logs;
}
function formatTraceEntry({ vnode, recurseCount }) {
  const postfix = recurseCount > 0 ? `... (${recurseCount} recursive calls)` : ``;
  const isRoot = vnode.component ? vnode.component.parent == null : false;
  const open = ` at <${formatComponentName(
    vnode.component,
    vnode.type,
    isRoot
  )}`;
  const close = `>` + postfix;
  return vnode.props ? [open, ...formatProps(vnode.props), close] : [open + close];
}
function formatProps(props) {
  const res = [];
  const keys = Object.keys(props);
  keys.slice(0, 3).forEach((key) => {
    res.push(...formatProp(key, props[key]));
  });
  if (keys.length > 3) {
    res.push(` ...`);
  }
  return res;
}
function formatProp(key, value, raw) {
  if (isString(value)) {
    value = JSON.stringify(value);
    return raw ? value : [`${key}=${value}`];
  } else if (typeof value === "number" || typeof value === "boolean" || value == null) {
    return raw ? value : [`${key}=${value}`];
  } else if (isRef(value)) {
    value = formatProp(key, toRaw(value.value), true);
    return raw ? value : [`${key}=Ref<`, value, `>`];
  } else if (isFunction(value)) {
    return [`${key}=fn${value.name ? `<${value.name}>` : ``}`];
  } else {
    value = toRaw(value);
    return raw ? value : [`${key}=`, value];
  }
}
function callWithErrorHandling(fn, instance, type, args) {
  try {
    return args ? fn(...args) : fn();
  } catch (err) {
    handleError(err, instance, type);
  }
}
function callWithAsyncErrorHandling(fn, instance, type, args) {
  if (isFunction(fn)) {
    const res = callWithErrorHandling(fn, instance, type, args);
    if (res && isPromise(res)) {
      res.catch((err) => {
        handleError(err, instance, type, void 0, true);
      });
    }
    return res;
  }
  if (isArray$1(fn)) {
    const values = [];
    for (let i = 0; i < fn.length; i++) {
      values.push(callWithAsyncErrorHandling(fn[i], instance, type, args));
    }
    return values;
  }
}
function handleError(err, instance, type, throwInDev = true, isAsyncError = false) {
  const contextVNode = instance ? instance.vnode : null;
  const { errorHandler, throwUnhandledErrorInProduction } = instance && instance.appContext.config || EMPTY_OBJ;
  if (instance) {
    let cur = instance.parent;
    const exposedInstance = instance.proxy;
    const errorInfo = `https://vuejs.org/error-reference/#runtime-${type}`;
    while (cur) {
      const errorCapturedHooks = cur.ec;
      if (errorCapturedHooks && !cur.isUnmounted && // Async failures may outlive stopped scopes whose unmount effects
      // are deferred or discarded by Suspense.
      (!isAsyncError || cur.scope.active)) {
        for (let i = 0; i < errorCapturedHooks.length; i++) {
          if (errorCapturedHooks[i](err, exposedInstance, errorInfo) === false) {
            return;
          }
        }
      }
      cur = cur.parent;
    }
    if (errorHandler) {
      pauseTracking();
      callWithErrorHandling(errorHandler, null, 10, [
        err,
        exposedInstance,
        errorInfo
      ]);
      resetTracking();
      return;
    }
  }
  logError(err, type, contextVNode, throwInDev, throwUnhandledErrorInProduction);
}
function logError(err, type, contextVNode, throwInDev = true, throwInProd = false) {
  if (throwInProd) {
    throw err;
  } else {
    console.error(err);
  }
}

const queue = [];
let flushIndex = -1;
const pendingPostFlushCbs = [];
let activePostFlushCbs = null;
let postFlushIndex = 0;
const resolvedPromise = /* @__PURE__ */ Promise.resolve();
let currentFlushPromise = null;
function nextTick(fn) {
  const p = currentFlushPromise || resolvedPromise;
  return fn ? p.then(this ? fn.bind(this) : fn) : p;
}
function findInsertionIndex$1(id) {
  let start = flushIndex + 1;
  let end = queue.length;
  while (start < end) {
    const middle = start + end >>> 1;
    const middleJob = queue[middle];
    const middleJobId = getId(middleJob);
    if (middleJobId < id || middleJobId === id && middleJob.flags & 2) {
      start = middle + 1;
    } else {
      end = middle;
    }
  }
  return start;
}
function queueJob(job) {
  if (!(job.flags & 1)) {
    const jobId = getId(job);
    const lastJob = queue[queue.length - 1];
    if (!lastJob || // fast path when the job id is larger than the tail
    !(job.flags & 2) && jobId >= getId(lastJob)) {
      queue.push(job);
    } else {
      queue.splice(findInsertionIndex$1(jobId), 0, job);
    }
    job.flags |= 1;
    queueFlush();
  }
}
function queueFlush() {
  if (!currentFlushPromise) {
    currentFlushPromise = resolvedPromise.then(flushJobs);
  }
}
function queuePostFlushCb(cb) {
  if (!isArray$1(cb)) {
    if (activePostFlushCbs && cb.id === -1) {
      activePostFlushCbs.splice(postFlushIndex + 1, 0, cb);
    } else if (!(cb.flags & 1)) {
      pendingPostFlushCbs.push(cb);
      cb.flags |= 1;
    }
  } else {
    for (let i = 0; i < cb.length; i++) {
      pendingPostFlushCbs.push(cb[i]);
    }
  }
  queueFlush();
}
function flushPreFlushCbs(instance, minUid, seen, i = flushIndex + 1) {
  for (; i < queue.length; i++) {
    const cb = queue[i];
    if (cb && cb.flags & 2) {
      if (instance && cb.id !== instance.uid || minUid !== void 0 && !(cb.id >= minUid)) {
        continue;
      }
      queue.splice(i, 1);
      i = instance ? i - 1 : flushIndex;
      if (cb.flags & 4) {
        cb.flags &= -2;
      }
      cb();
      if (!(cb.flags & 4)) {
        cb.flags &= -2;
      }
    }
  }
}
function flushPostFlushCbs(seen, skip, minUid = 0) {
  if (pendingPostFlushCbs.length) {
    let cbs = pendingPostFlushCbs;
    let kept = 0;
    if (skip) {
      cbs = [];
      for (let i = 0; i < pendingPostFlushCbs.length; i++) {
        const cb = pendingPostFlushCbs[i];
        if (cb.i !== void 0 ? !cb.i || cb.i.uid < minUid : skip.has(cb)) {
          pendingPostFlushCbs[kept++] = cb;
        } else {
          cbs.push(cb);
        }
      }
    }
    const deduped = [...new Set(cbs)].sort((a, b) => getId(a) - getId(b));
    pendingPostFlushCbs.length = kept;
    if (activePostFlushCbs) {
      for (let i = 0; i < deduped.length; i++) {
        activePostFlushCbs.push(deduped[i]);
      }
      return;
    }
    activePostFlushCbs = deduped;
    for (postFlushIndex = 0; postFlushIndex < activePostFlushCbs.length; postFlushIndex++) {
      const cb = activePostFlushCbs[postFlushIndex];
      if (cb.flags & 4) {
        cb.flags &= -2;
      }
      if (!(cb.flags & 8)) cb();
      cb.flags &= -2;
    }
    activePostFlushCbs = null;
    postFlushIndex = 0;
  }
}
let isFlushing = false;
function flushOnAppMount(fn, minUid) {
  if (isFlushing) {
    fn();
    return;
  }
  const queued = minUid === void 0 ? void 0 : new Set(pendingPostFlushCbs);
  fn();
  isFlushing = true;
  try {
    flushPreFlushCbs(void 0, minUid);
    flushPostFlushCbs(void 0, queued, minUid);
  } finally {
    isFlushing = false;
  }
}
const getId = (job) => job.id == null ? job.flags & 2 ? -1 : Infinity : job.id;
function flushJobs(seen) {
  const check = NOOP;
  try {
    for (flushIndex = 0; flushIndex < queue.length; flushIndex++) {
      const job = queue[flushIndex];
      if (job && !(job.flags & 8)) {
        if (!!("production" !== "production") && check(job)) ;
        if (job.flags & 4) {
          job.flags &= ~1;
        }
        callWithErrorHandling(
          job,
          job.i,
          job.i ? 15 : 14
        );
        if (!(job.flags & 4)) {
          job.flags &= ~1;
        }
      }
    }
  } finally {
    for (; flushIndex < queue.length; flushIndex++) {
      const job = queue[flushIndex];
      if (job) {
        job.flags &= -2;
      }
    }
    flushIndex = -1;
    queue.length = 0;
    flushPostFlushCbs();
    currentFlushPromise = null;
    if (queue.length || pendingPostFlushCbs.length) {
      flushJobs();
    }
  }
}

let currentRenderingInstance = null;
let currentScopeId = null;
function setCurrentRenderingInstance(instance) {
  const prev = currentRenderingInstance;
  currentRenderingInstance = instance;
  currentScopeId = instance && instance.type.__scopeId || null;
  return prev;
}
function withCtx(fn, ctx = currentRenderingInstance, isNonScopedSlot) {
  if (!ctx) return fn;
  if (fn._n) {
    return fn;
  }
  const renderFnWithContext = (...args) => {
    if (renderFnWithContext._d) {
      setBlockTracking(-1);
    }
    const prevInstance = setCurrentRenderingInstance(ctx);
    const prevStackSize = blockStack.length;
    let res;
    try {
      res = fn(...args);
    } finally {
      for (let i = blockStack.length; i > prevStackSize; i--) closeBlock();
      setCurrentRenderingInstance(prevInstance);
      if (renderFnWithContext._d) {
        setBlockTracking(1);
      }
    }
    return res;
  };
  renderFnWithContext._n = true;
  renderFnWithContext._c = true;
  renderFnWithContext._d = true;
  return renderFnWithContext;
}
function withDirectives(vnode, directives) {
  if (currentRenderingInstance === null) {
    return vnode;
  }
  const instance = getComponentPublicInstance(currentRenderingInstance);
  const bindings = vnode.dirs || (vnode.dirs = []);
  for (let i = 0; i < directives.length; i++) {
    let [dir, value, arg, modifiers = EMPTY_OBJ] = directives[i];
    if (dir) {
      if (isFunction(dir)) {
        dir = {
          mounted: dir,
          updated: dir
        };
      }
      if (dir.deep) {
        traverse(value);
      }
      bindings.push({
        dir,
        instance,
        value,
        oldValue: void 0,
        arg,
        modifiers
      });
    }
  }
  return vnode;
}
function invokeDirectiveHook(vnode, prevVNode, instance, name) {
  let hookVNode = vnode;
  if (name === "beforeMount") {
    vnode._mount = vnode;
  } else if (name === "beforeUpdate") {
    const mount = prevVNode && prevVNode._mount;
    if (mount) {
      mount._latest = vnode;
      vnode._mount = mount;
    }
  } else if (name === "mounted") {
    const latest = vnode._latest;
    vnode._mount = vnode._latest = void 0;
    if (latest) {
      hookVNode = latest;
      latest._mount = void 0;
    }
  }
  const bindings = hookVNode.dirs;
  const oldBindings = prevVNode && prevVNode.dirs;
  for (let i = 0; i < bindings.length; i++) {
    let binding = bindings[i];
    if (oldBindings) {
      binding.oldValue = oldBindings[i].value;
    } else if (name === "mounted" && binding.oldValue !== void 0) {
      binding = extend({}, binding, { oldValue: void 0 });
    }
    let hook = binding.dir[name];
    if (hook) {
      pauseTracking();
      callWithAsyncErrorHandling(hook, instance, 8, [
        vnode.el,
        binding,
        hookVNode,
        prevVNode
      ]);
      resetTracking();
    }
  }
}

function provide(key, value) {
  if (currentInstance) {
    let provides = currentInstance.provides;
    const parentProvides = currentInstance.parent && currentInstance.parent.provides;
    if (parentProvides === provides) {
      provides = currentInstance.provides = Object.create(parentProvides);
    }
    provides[key] = value;
  }
}
function inject(key, defaultValue, treatDefaultAsFactory = false) {
  const instance = getCurrentInstance();
  if (instance || currentApp) {
    let provides = currentApp ? currentApp._context.provides : instance ? instance.parent == null || instance.ce ? instance.vnode.appContext && instance.vnode.appContext.provides : instance.parent.provides : void 0;
    if (provides && key in provides) {
      return provides[key];
    } else if (arguments.length > 1) {
      return treatDefaultAsFactory && isFunction(defaultValue) ? defaultValue.call(instance && instance.proxy) : defaultValue;
    } else ;
  }
}
function hasInjectionContext() {
  return !!(getCurrentInstance() || currentApp);
}

const ssrContextKey = /* @__PURE__ */ Symbol.for("v-scx");
const useSSRContext = () => {
  {
    const ctx = inject(ssrContextKey);
    return ctx;
  }
};
function watch(source, cb, options) {
  return doWatch(source, cb, options);
}
function doWatch(source, cb, options = EMPTY_OBJ) {
  const { immediate, deep, flush, once } = options;
  const baseWatchOptions = extend({}, options);
  const runsImmediately = cb && immediate || !cb && flush !== "post";
  let ssrCleanup;
  if (isInSSRComponentSetup) {
    if (flush === "sync") {
      const ctx = useSSRContext();
      ssrCleanup = ctx.__watcherHandles || (ctx.__watcherHandles = []);
    } else if (!runsImmediately) {
      const watchStopHandle = () => {
      };
      watchStopHandle.stop = NOOP;
      watchStopHandle.resume = NOOP;
      watchStopHandle.pause = NOOP;
      return watchStopHandle;
    }
  }
  let instance = currentInstance;
  let watcherJob;
  if (instance && getCurrentScope() !== instance.scope) {
    if (instance.scope.active) {
      const ownerScope = instance.scope.run(() => new EffectScope());
      ownerScope.run(
        () => onScopeDispose(
          () => (
            // deferred: the watchers this unmount stops still report to the owner
            Promise.resolve().then(() => {
              instance = null;
              if (watcherJob) watcherJob.i = null;
            })
          )
        )
      );
      baseWatchOptions.onStop = () => ownerScope.stop();
    } else {
      instance = null;
    }
  }
  baseWatchOptions.call = (fn, type, args) => callWithAsyncErrorHandling(fn, instance, type, args);
  let isPre = false;
  if (flush === "post") {
    baseWatchOptions.scheduler = (job) => {
      job.i = instance;
      queuePostRenderEffect(job, instance && instance.suspense);
    };
  } else if (flush !== "sync") {
    isPre = true;
    baseWatchOptions.scheduler = (job, isFirstRun) => {
      if (isFirstRun) {
        job();
      } else {
        queueJob(job);
      }
    };
  }
  baseWatchOptions.augmentJob = (job) => {
    watcherJob = job;
    if (cb) {
      job.flags |= 4;
    }
    if (isPre) {
      job.flags |= 2;
      if (instance) {
        job.id = instance.uid;
        job.i = instance;
      }
    }
  };
  const watchHandle = watch$1(source, cb, baseWatchOptions);
  if (isInSSRComponentSetup) {
    if (ssrCleanup) {
      ssrCleanup.push(watchHandle);
    } else if (runsImmediately) {
      watchHandle();
    }
  }
  return watchHandle;
}
function instanceWatch(source, value, options) {
  const publicThis = this.proxy;
  const getter = isString(source) ? source.includes(".") ? createPathGetter(publicThis, source) : () => publicThis[source] : source.bind(publicThis, publicThis);
  let cb;
  if (isFunction(value)) {
    cb = value;
  } else {
    cb = value.handler;
    options = value;
  }
  const reset = setCurrentInstance(this);
  const res = doWatch(getter, cb.bind(publicThis), options);
  reset();
  return res;
}
function createPathGetter(ctx, path) {
  const segments = path.split(".");
  return () => {
    let cur = ctx;
    for (let i = 0; i < segments.length && cur; i++) {
      cur = cur[segments[i]];
    }
    return cur;
  };
}

const pendingMounts = /* @__PURE__ */ new WeakMap();
const TeleportEndKey = /* @__PURE__ */ Symbol("_vte");
const isTeleport = (type) => type.__isTeleport;
const isTeleportDisabled = (props) => props && (props.disabled || props.disabled === "");
const isTeleportDeferred = (props) => props && (props.defer || props.defer === "");
const isTargetSVG = (target) => typeof SVGElement !== "undefined" && target instanceof SVGElement;
const isTargetMathML = (target) => typeof MathMLElement === "function" && target instanceof MathMLElement;
const resolveTarget = (props, select) => {
  const targetSelector = props && props.to;
  if (isString(targetSelector)) {
    if (!select) {
      return null;
    } else {
      const target = select(targetSelector);
      return target;
    }
  } else {
    return targetSelector;
  }
};
const TeleportImpl = {
  name: "Teleport",
  __isTeleport: true,
  process(n1, n2, container, anchor, parentComponent, parentSuspense, namespace, slotScopeIds, optimized, internals) {
    const {
      mc: mountChildren,
      pc: patchChildren,
      pbc: patchBlockChildren,
      o: { insert, querySelector, createText, createComment, parentNode }
    } = internals;
    const disabled = isTeleportDisabled(n2.props);
    let { dynamicChildren } = n2;
    const mount = (vnode, container2, anchor2) => {
      if (vnode.shapeFlag & 16) {
        mountChildren(
          vnode.children,
          container2,
          anchor2,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds,
          optimized
        );
      }
    };
    const mountToTarget = (vnode = n2) => {
      const disabled2 = isTeleportDisabled(vnode.props);
      const target = vnode.target = resolveTarget(vnode.props, querySelector);
      const targetAnchor = prepareAnchor(target, vnode, createText, insert);
      if (target) {
        if (namespace !== "svg" && isTargetSVG(target)) {
          namespace = "svg";
        } else if (namespace !== "mathml" && isTargetMathML(target)) {
          namespace = "mathml";
        }
        if (parentComponent && parentComponent.isCE) {
          (parentComponent.ce._teleportTargets || (parentComponent.ce._teleportTargets = /* @__PURE__ */ new Set())).add(target);
        }
        if (!disabled2) {
          mount(vnode, target, targetAnchor);
          updateCssVars(vnode, false);
        }
      }
    };
    const queuePendingMount = (vnode) => {
      const mountJob = () => {
        if (pendingMounts.get(vnode) !== mountJob) return;
        pendingMounts.delete(vnode);
        if (isTeleportDisabled(vnode.props)) {
          const mountContainer = parentNode(vnode.el) || container;
          mount(vnode, mountContainer, vnode.anchor);
          updateCssVars(vnode, true);
        }
        mountToTarget(vnode);
      };
      pendingMounts.set(vnode, mountJob);
      queuePostRenderEffect(mountJob, parentSuspense);
    };
    if (n1 == null) {
      const placeholder = n2.el = createText("");
      const mainAnchor = n2.anchor = createText("");
      insert(placeholder, container, anchor);
      insert(mainAnchor, container, anchor);
      if (isTeleportDeferred(n2.props) || parentSuspense && parentSuspense.pendingBranch) {
        queuePendingMount(n2);
        return;
      }
      if (disabled) {
        mount(n2, container, mainAnchor);
        updateCssVars(n2, true);
      }
      mountToTarget();
    } else {
      n2.el = n1.el;
      const mainAnchor = n2.anchor = n1.anchor;
      const pendingMount = pendingMounts.get(n1);
      if (pendingMount) {
        pendingMount.flags |= 8;
        pendingMounts.delete(n1);
        queuePendingMount(n2);
        return;
      }
      n2.targetStart = n1.targetStart;
      const target = n2.target = n1.target;
      const targetAnchor = n2.targetAnchor = n1.targetAnchor;
      const wasDisabled = isTeleportDisabled(n1.props);
      const currentContainer = wasDisabled ? container : target;
      const currentAnchor = wasDisabled ? mainAnchor : targetAnchor;
      if (namespace === "svg" || isTargetSVG(target)) {
        namespace = "svg";
      } else if (namespace === "mathml" || isTargetMathML(target)) {
        namespace = "mathml";
      }
      if (dynamicChildren) {
        patchBlockChildren(
          n1.dynamicChildren,
          dynamicChildren,
          currentContainer,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds
        );
        traverseStaticChildren(n1, n2, true);
      } else if (!optimized) {
        patchChildren(
          n1,
          n2,
          currentContainer,
          currentAnchor,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds,
          false
        );
      }
      if (disabled) {
        if (!wasDisabled) {
          moveTeleport(
            n2,
            container,
            mainAnchor,
            internals,
            1
          );
        } else {
          if (n2.props && n1.props && n2.props.to !== n1.props.to) {
            n2.props.to = n1.props.to;
          }
        }
      } else {
        if ((n2.props && n2.props.to) !== (n1.props && n1.props.to)) {
          const nextTarget = resolveTarget(n2.props, querySelector);
          if (nextTarget) {
            n2.target = nextTarget;
            moveTeleport(
              n2,
              nextTarget,
              null,
              internals,
              0
            );
          }
        } else if (wasDisabled) {
          moveTeleport(
            n2,
            target,
            targetAnchor,
            internals,
            1
          );
        }
      }
      updateCssVars(n2, disabled);
    }
  },
  remove(vnode, parentComponent, parentSuspense, { um: unmount, o: { remove: hostRemove } }, doRemove) {
    const {
      shapeFlag,
      children,
      anchor,
      targetStart,
      targetAnchor,
      target,
      props
    } = vnode;
    const disabled = isTeleportDisabled(props);
    const shouldRemove = doRemove || !disabled;
    const pendingMount = pendingMounts.get(vnode);
    if (pendingMount) {
      pendingMount.flags |= 8;
      pendingMounts.delete(vnode);
    }
    if (target) {
      hostRemove(targetStart);
      hostRemove(targetAnchor);
    }
    doRemove && hostRemove(anchor);
    if (!pendingMount && (disabled || target) && shapeFlag & 16) {
      for (let i = 0; i < children.length; i++) {
        const child = children[i];
        unmount(
          child,
          parentComponent,
          parentSuspense,
          shouldRemove,
          !!child.dynamicChildren
        );
      }
    }
  },
  move: moveTeleport,
  hydrate: hydrateTeleport
};
function moveTeleport(vnode, container, parentAnchor, { o: { insert }, m: move }, moveType = 2) {
  if (moveType === 0) {
    if (vnode.targetStart) {
      insert(vnode.targetStart, container, parentAnchor);
    }
    insert(vnode.targetAnchor, container, parentAnchor);
    parentAnchor = vnode.targetAnchor;
  }
  const { el, anchor, shapeFlag, children, props } = vnode;
  const isReorder = moveType === 2;
  if (isReorder) {
    insert(el, container, parentAnchor);
  }
  if (!pendingMounts.has(vnode) && (!isReorder || isTeleportDisabled(props))) {
    if (shapeFlag & 16) {
      for (let i = 0; i < children.length; i++) {
        move(
          children[i],
          container,
          parentAnchor,
          2
        );
      }
    }
  }
  if (isReorder) {
    insert(anchor, container, parentAnchor);
  }
}
function hydrateTeleport(node, vnode, parentComponent, parentSuspense, slotScopeIds, optimized, {
  o: { nextSibling, parentNode, querySelector, insert, createText }
}, hydrateChildren) {
  function hydrateAnchor(target2, targetNode) {
    let targetAnchor = targetNode;
    while (targetAnchor) {
      if (targetAnchor && targetAnchor.nodeType === 8) {
        if (targetAnchor.data === "teleport start anchor") {
          vnode.targetStart = targetAnchor;
        } else if (targetAnchor.data === "teleport anchor") {
          vnode.targetAnchor = targetAnchor;
          target2._lpa = vnode.targetAnchor && nextSibling(vnode.targetAnchor);
          break;
        }
      }
      targetAnchor = nextSibling(targetAnchor);
    }
  }
  function hydrateDisabledTeleport(node2, vnode2) {
    vnode2.anchor = hydrateChildren(
      nextSibling(node2),
      vnode2,
      parentNode(node2),
      parentComponent,
      parentSuspense,
      slotScopeIds,
      optimized
    );
  }
  const target = vnode.target = resolveTarget(
    vnode.props,
    querySelector
  );
  const disabled = isTeleportDisabled(vnode.props);
  if (target) {
    const targetNode = target._lpa || target.firstChild;
    if (vnode.shapeFlag & 16) {
      if (disabled) {
        hydrateAnchor(target, targetNode);
        hydrateDisabledTeleport(node, vnode);
        if (!vnode.targetAnchor) {
          prepareAnchor(
            target,
            vnode,
            createText,
            insert,
            // if target is the same as the main view, insert anchors before current node
            // to avoid hydrating mismatch
            parentNode(node) === target ? node : null
          );
        }
      } else {
        vnode.anchor = nextSibling(node);
        hydrateAnchor(target, targetNode);
        const hasSSRAnchor = !!vnode.targetAnchor;
        if (!hasSSRAnchor) {
          prepareAnchor(target, vnode, createText, insert);
        }
        hydrateChildren(
          // #15937 without SSR anchors, mount instead of hydrating unrelated nodes.
          hasSSRAnchor ? targetNode && nextSibling(targetNode) : null,
          vnode,
          target,
          parentComponent,
          parentSuspense,
          slotScopeIds,
          optimized,
          vnode.targetAnchor
        );
      }
    }
    updateCssVars(vnode, disabled);
  } else if (disabled) {
    if (vnode.shapeFlag & 16) {
      hydrateDisabledTeleport(node, vnode);
      vnode.targetStart = node;
      vnode.targetAnchor = nextSibling(node);
    }
  }
  return vnode.anchor && nextSibling(vnode.anchor);
}
const Teleport = TeleportImpl;
function updateCssVars(vnode, isDisabled) {
  const ctx = vnode.ctx;
  if (ctx && ctx.ut) {
    if (isDisabled) {
      ctx.ut(vnode.el, vnode.anchor);
    } else {
      ctx.ut(vnode.targetStart, vnode.targetAnchor);
    }
  }
}
function prepareAnchor(target, vnode, createText, insert, anchor = null) {
  const targetStart = vnode.targetStart = createText("");
  const targetAnchor = vnode.targetAnchor = createText("");
  targetStart[TeleportEndKey] = targetAnchor;
  if (target) {
    insert(targetStart, target, anchor);
    insert(targetAnchor, target, anchor);
  }
  return targetAnchor;
}

const leaveCbKey = /* @__PURE__ */ Symbol("_leaveCb");
const enterCbKey$1 = /* @__PURE__ */ Symbol("_enterCb");
function useTransitionState() {
  const state = {
    isMounted: false,
    isLeaving: false,
    isUnmounting: false,
    leavingVNodes: /* @__PURE__ */ new Map()
  };
  onMounted(() => {
    state.isMounted = true;
  });
  onBeforeUnmount(() => {
    state.isUnmounting = true;
  });
  return state;
}
const TransitionHookValidator = [Function, Array];
const BaseTransitionPropsValidators = {
  mode: String,
  appear: Boolean,
  persisted: Boolean,
  // enter
  onBeforeEnter: TransitionHookValidator,
  onEnter: TransitionHookValidator,
  onAfterEnter: TransitionHookValidator,
  onEnterCancelled: TransitionHookValidator,
  // leave
  onBeforeLeave: TransitionHookValidator,
  onLeave: TransitionHookValidator,
  onAfterLeave: TransitionHookValidator,
  onLeaveCancelled: TransitionHookValidator,
  // appear
  onBeforeAppear: TransitionHookValidator,
  onAppear: TransitionHookValidator,
  onAfterAppear: TransitionHookValidator,
  onAppearCancelled: TransitionHookValidator
};
const BaseTransitionImpl = {
  name: `BaseTransition`,
  props: BaseTransitionPropsValidators,
  setup(props, { slots }) {
    const instance = getCurrentInstance();
    const state = useTransitionState();
    return () => {
      const children = slots.default && getTransitionRawChildren(slots.default(), true);
      const child = children && children.length ? findNonCommentChild(children) : (
        // Keep explicit default-slot conditionals on the same transition path
        // as regular v-if branches, which render a comment placeholder.
        instance.subTree ? createCommentVNode() : void 0
      );
      if (!child) {
        return;
      }
      const rawProps = toRaw(props);
      const { mode } = rawProps;
      if (state.isLeaving) {
        return emptyPlaceholder(child);
      }
      const innerChild = getInnerChild$1(child);
      if (!innerChild) {
        return emptyPlaceholder(child);
      }
      const enterHooks = resolveTransitionHooks(
        innerChild,
        rawProps,
        state,
        instance
      );
      if (innerChild.type !== Comment) {
        setTransitionHooks(innerChild, enterHooks);
      }
      let oldInnerChild = instance.subTree && getInnerChild$1(instance.subTree);
      if (oldInnerChild && oldInnerChild.type !== Comment && !isSameVNodeType(oldInnerChild, innerChild) && getTransitionRoot(instance.subTree)) {
        let leavingHooks = resolveTransitionHooks(
          oldInnerChild,
          rawProps,
          state,
          instance
        );
        setTransitionHooks(oldInnerChild, leavingHooks);
        if (mode === "out-in" && innerChild.type !== Comment) {
          state.isLeaving = true;
          leavingHooks.afterLeave = () => {
            state.isLeaving = false;
            if (!(instance.job.flags & 8)) {
              if (instance.effect.flags & 2) {
                const job = () => {
                  if (!(instance.job.flags & 8)) {
                    instance.update();
                  }
                };
                job.i = instance;
                queueJob(job);
              } else {
                instance.update();
              }
            }
            delete leavingHooks.afterLeave;
            oldInnerChild = void 0;
          };
          return emptyPlaceholder(child);
        } else if (mode === "in-out" && innerChild.type !== Comment) {
          leavingHooks.delayLeave = (el, earlyRemove, delayedLeave) => {
            const leavingVNodesCache = getLeavingNodesForType(
              state,
              oldInnerChild
            );
            leavingVNodesCache[String(oldInnerChild.key)] = oldInnerChild;
            el[leaveCbKey] = () => {
              earlyRemove();
              el[leaveCbKey] = void 0;
              delete enterHooks.delayedLeave;
              delete leavingHooks.delayLeave;
              oldInnerChild = void 0;
            };
            enterHooks.delayedLeave = () => {
              delayedLeave();
              delete enterHooks.delayedLeave;
              delete leavingHooks.delayLeave;
              oldInnerChild = void 0;
            };
          };
        } else {
          oldInnerChild = void 0;
        }
      } else if (oldInnerChild) {
        oldInnerChild = void 0;
      }
      return child;
    };
  }
};
function findNonCommentChild(children) {
  let child = children[0];
  if (children.length > 1) {
    for (const c of children) {
      if (c.type !== Comment) {
        child = c;
        break;
      }
    }
  }
  return child;
}
const BaseTransition = BaseTransitionImpl;
function getLeavingNodesForType(state, vnode) {
  const { leavingVNodes } = state;
  let leavingVNodesCache = leavingVNodes.get(vnode.type);
  if (!leavingVNodesCache) {
    leavingVNodesCache = /* @__PURE__ */ Object.create(null);
    leavingVNodes.set(vnode.type, leavingVNodesCache);
  }
  return leavingVNodesCache;
}
function resolveTransitionHooks(vnode, props, state, instance) {
  const {
    appear,
    mode,
    persisted = false,
    onBeforeEnter,
    onEnter,
    onAfterEnter,
    onEnterCancelled,
    onBeforeLeave,
    onLeave,
    onAfterLeave,
    onLeaveCancelled,
    onBeforeAppear,
    onAppear,
    onAfterAppear,
    onAppearCancelled
  } = props;
  const key = String(vnode.key);
  const leavingVNodesCache = getLeavingNodesForType(state, vnode);
  const callHook = (hook, args) => {
    hook && callWithAsyncErrorHandling(
      hook,
      instance,
      9,
      args
    );
  };
  const callAsyncHook = (hook, args) => {
    const done = args[1];
    callHook(hook, args);
    if (isArray$1(hook)) {
      if (hook.every((hook2) => hook2.length <= 1)) done();
    } else if (hook.length <= 1) {
      done();
    }
  };
  const hooks = {
    mode,
    persisted,
    beforeEnter(el) {
      let hook = onBeforeEnter;
      if (!state.isMounted) {
        if (appear) {
          hook = onBeforeAppear || onBeforeEnter;
        } else {
          return;
        }
      }
      if (el[leaveCbKey]) {
        el[leaveCbKey](
          true
          /* cancelled */
        );
      }
      const leavingVNode = leavingVNodesCache[key];
      if (leavingVNode && isSameVNodeType(vnode, leavingVNode)) {
        let leavingCb = leavingVNode.el[leaveCbKey];
        if (!leavingCb) {
          const leavingRoot = getTransitionRoot(leavingVNode);
          leavingCb = leavingRoot && leavingRoot.el[leaveCbKey];
        }
        if (leavingCb) {
          leavingCb();
        }
      }
      callHook(hook, [el]);
    },
    enter(el) {
      if (el[leaveCbKey]) {
        if (hooks.delayedLeave) hooks.delayedLeave();
        return;
      }
      let hook = onEnter;
      let afterHook = onAfterEnter;
      let cancelHook = onEnterCancelled;
      if (!state.isMounted) {
        if (appear) {
          hook = onAppear || onEnter;
          afterHook = onAfterAppear || onAfterEnter;
          cancelHook = onAppearCancelled || onEnterCancelled;
        } else {
          return;
        }
      }
      let called = false;
      el[enterCbKey$1] = (cancelled) => {
        if (called) return;
        called = true;
        if (cancelled) {
          callHook(cancelHook, [el]);
        } else {
          callHook(afterHook, [el]);
        }
        if (hooks.delayedLeave) {
          hooks.delayedLeave();
        }
        el[enterCbKey$1] = void 0;
      };
      const done = el[enterCbKey$1].bind(null, false);
      if (hook) {
        callAsyncHook(hook, [el, done]);
      } else {
        done();
      }
    },
    leave(el, remove) {
      const key2 = String(vnode.key);
      if (el[enterCbKey$1]) {
        el[enterCbKey$1](
          true
          /* cancelled */
        );
      }
      if (state.isUnmounting) {
        return remove();
      }
      callHook(onBeforeLeave, [el]);
      let called = false;
      el[leaveCbKey] = (cancelled) => {
        if (called) return;
        called = true;
        remove();
        if (cancelled) {
          callHook(onLeaveCancelled, [el]);
        } else {
          callHook(onAfterLeave, [el]);
        }
        el[leaveCbKey] = void 0;
        if (leavingVNodesCache[key2] === vnode) {
          delete leavingVNodesCache[key2];
        }
      };
      const done = el[leaveCbKey].bind(null, false);
      leavingVNodesCache[key2] = vnode;
      if (onLeave) {
        callAsyncHook(onLeave, [el, done]);
      } else {
        done();
      }
    },
    clone(vnode2) {
      const cloned = resolveTransitionHooks(vnode2, props, state, instance);
      cloned.afterLeave = () => {
        if (hooks.afterLeave) hooks.afterLeave();
      };
      cloned.delayLeave = (el, earlyRemove, delayedLeave) => {
        if (hooks.delayLeave) {
          hooks.delayLeave(el, earlyRemove, delayedLeave);
        } else {
          delayedLeave();
        }
      };
      cloned.delayedLeave = () => {
        if (hooks.delayedLeave) hooks.delayedLeave();
      };
      return cloned;
    }
  };
  return hooks;
}
function emptyPlaceholder(vnode) {
  if (isKeepAlive(vnode)) {
    vnode = cloneVNode(vnode);
    vnode.children = null;
    return vnode;
  }
}
function getInnerChild$1(vnode) {
  if (!isKeepAlive(vnode)) {
    if (isTeleport(vnode.type) && vnode.children) {
      return findNonCommentChild(vnode.children);
    }
    return vnode;
  }
  if (vnode.component) {
    return vnode.component.subTree;
  }
  const { shapeFlag, children } = vnode;
  if (children) {
    if (shapeFlag & 16) {
      return children[0];
    }
    if (shapeFlag & 32 && isFunction(children.default)) {
      return children.default();
    }
  }
}
function setTransitionHooks(vnode, hooks) {
  if (vnode.shapeFlag & 6 && vnode.component) {
    vnode.transition = hooks;
    const subTree = vnode.component.subTree;
    setTransitionHooks(
      isTeleport(subTree.type) ? getInnerChild$1(subTree) || subTree : subTree,
      hooks
    );
  } else if (vnode.shapeFlag & 128) {
    const suspense = vnode.suspense;
    if (suspense) {
      const branch = suspense.isHydrating ? suspense.pendingBranch : suspense.activeBranch;
      if (branch) {
        setTransitionHooks(branch, hooks.clone(branch));
      }
    } else {
      vnode.ssContent.transition = hooks.clone(vnode.ssContent);
      vnode.ssFallback.transition = hooks.clone(vnode.ssFallback);
    }
  } else {
    vnode.transition = hooks;
    if (vnode.type === Fragment && isArray$1(vnode.children)) {
      const child = filterSingleRoot(vnode.children, false);
      if (child) {
        setTransitionHooks(child, hooks);
      }
    }
  }
}
function getTransitionRawChildren(children, keepComment = false, parentKey) {
  let ret = [];
  let keyedFragmentCount = 0;
  for (let i = 0; i < children.length; i++) {
    let child = children[i];
    const key = parentKey == null ? child.key : String(parentKey) + String(child.key != null ? child.key : i);
    if (child.type === Fragment) {
      if (child.patchFlag & 128) keyedFragmentCount++;
      ret = ret.concat(
        getTransitionRawChildren(child.children, keepComment, key)
      );
    } else if (keepComment || child.type !== Comment) {
      ret.push(key != null ? cloneVNode(child, { key }) : child);
    }
  }
  if (keyedFragmentCount > 1) {
    for (let i = 0; i < ret.length; i++) {
      ret[i].patchFlag = -2;
    }
  }
  return ret;
}
function getTransitionRoot(vnode) {
  if (vnode.component) {
    return getTransitionRoot(vnode.component.subTree);
  }
  if (vnode.type === Fragment) {
    const child = isArray$1(vnode.children) && filterSingleRoot(vnode.children, false);
    return child ? getTransitionRoot(child) : void 0;
  }
  if (vnode.type !== Comment) {
    return vnode;
  }
}

// @__NO_SIDE_EFFECTS__
function defineComponent(options, extraOptions) {
  return isFunction(options) ? (
    // #8236: extend call and options.name access are considered side-effects
    // by Rollup, so we have to wrap it in a pure-annotated IIFE.
    /* @__PURE__ */ (() => extend({ name: options.name }, extraOptions, { setup: options }))()
  ) : options;
}
function markAsyncBoundary(instance) {
  instance.ids = [instance.ids[0] + instance.ids[2]++ + "-", 0, 0];
}
function isTemplateRefKey(refs, key) {
  let desc;
  return !!((desc = Object.getOwnPropertyDescriptor(refs, key)) && !desc.configurable);
}

const pendingSetRefMap = /* @__PURE__ */ new WeakMap();
function setRef(rawRef, oldRawRef, parentSuspense, vnode, isUnmount = false) {
  if (isArray$1(rawRef)) {
    rawRef.forEach(
      (r, i) => setRef(
        r,
        oldRawRef && (isArray$1(oldRawRef) ? oldRawRef[i] : oldRawRef),
        parentSuspense,
        vnode,
        isUnmount
      )
    );
    return;
  }
  if (isAsyncWrapper(vnode) && !isUnmount) {
    if (vnode.shapeFlag & 512 && vnode.type.__asyncResolved && vnode.component.subTree.component) {
      setRef(rawRef, oldRawRef, parentSuspense, vnode.component.subTree);
    }
    return;
  }
  const refValue = vnode.shapeFlag & 4 ? getComponentPublicInstance(vnode.component) : vnode.el;
  const value = isUnmount ? null : refValue;
  const { i: owner, r: ref } = rawRef;
  const oldRef = oldRawRef && oldRawRef.r;
  const refs = owner.refs === EMPTY_OBJ ? owner.refs = {} : owner.refs;
  const setupState = owner.setupState;
  const rawSetupState = toRaw(setupState);
  const canSetSetupRef = setupState === EMPTY_OBJ ? NO : (key) => {
    if (isTemplateRefKey(refs, key)) {
      return false;
    }
    return hasOwn(rawSetupState, key);
  };
  const canSetRef = (ref2, key) => {
    if (key && isTemplateRefKey(refs, key)) {
      return false;
    }
    return true;
  };
  if (oldRef != null && oldRef !== ref) {
    invalidatePendingSetRef(oldRawRef);
    if (isString(oldRef)) {
      refs[oldRef] = null;
      if (canSetSetupRef(oldRef)) {
        setupState[oldRef] = null;
      }
    } else if (isRef(oldRef)) {
      const oldRawRefAtom = oldRawRef;
      if (canSetRef(oldRef, oldRawRefAtom.k)) {
        oldRef.value = null;
      }
      if (oldRawRefAtom.k) refs[oldRawRefAtom.k] = null;
    }
  }
  if (isFunction(ref)) {
    callWithErrorHandling(ref, owner, 12, [value, refs]);
  } else {
    const _isString = isString(ref);
    const _isRef = isRef(ref);
    if (_isString || _isRef) {
      const doSet = () => {
        if (rawRef.f) {
          const existing = _isString ? canSetSetupRef(ref) ? setupState[ref] : refs[ref] : canSetRef() || !rawRef.k ? ref.value : refs[rawRef.k];
          if (isUnmount) {
            isArray$1(existing) && remove(existing, refValue);
          } else {
            if (!isArray$1(existing)) {
              if (_isString) {
                refs[ref] = [refValue];
                if (canSetSetupRef(ref)) {
                  setupState[ref] = refs[ref];
                }
              } else {
                const newVal = [refValue];
                if (canSetRef(ref, rawRef.k)) {
                  ref.value = newVal;
                }
                if (rawRef.k) refs[rawRef.k] = newVal;
              }
            } else if (!existing.includes(refValue)) {
              existing.push(refValue);
            }
          }
        } else if (_isString) {
          refs[ref] = value;
          if (canSetSetupRef(ref)) {
            setupState[ref] = value;
          }
        } else if (_isRef) {
          if (canSetRef(ref, rawRef.k)) {
            ref.value = value;
          }
          if (rawRef.k) refs[rawRef.k] = value;
        } else ;
      };
      if (value) {
        const job = () => {
          doSet();
          pendingSetRefMap.delete(rawRef);
        };
        job.id = -1;
        pendingSetRefMap.set(rawRef, job);
        queuePostRenderEffect(job, parentSuspense);
      } else {
        invalidatePendingSetRef(rawRef);
        doSet();
      }
    }
  }
}
function invalidatePendingSetRef(rawRef) {
  const pendingSetRef = pendingSetRefMap.get(rawRef);
  if (pendingSetRef) {
    pendingSetRef.flags |= 8;
    pendingSetRefMap.delete(rawRef);
  }
}
const isComment = (node) => node.nodeType === 8;

getGlobalThis().requestIdleCallback || ((cb) => setTimeout(cb, 1));
getGlobalThis().cancelIdleCallback || ((id) => clearTimeout(id));
function forEachElement(node, cb) {
  if (isComment(node) && node.data === "[") {
    let depth = 1;
    let next = node.nextSibling;
    while (next) {
      if (next.nodeType === 1) {
        const result = cb(next);
        if (result === false) {
          break;
        }
      } else if (isComment(next)) {
        if (next.data === "]") {
          if (--depth === 0) break;
        } else if (next.data === "[") {
          depth++;
        }
      }
      next = next.nextSibling;
    }
  } else {
    cb(node);
  }
}

const isAsyncWrapper = (i) => !!i.type.__asyncLoader;
// @__NO_SIDE_EFFECTS__
function defineAsyncComponent(source) {
  if (isFunction(source)) {
    source = { loader: source };
  }
  const {
    loader,
    loadingComponent,
    errorComponent,
    delay = 200,
    hydrate: hydrateStrategy,
    timeout,
    // undefined = never times out
    suspensible = true,
    onError: userOnError
  } = source;
  let pendingRequest = null;
  let resolvedComp;
  let retries = 0;
  const retry = () => {
    retries++;
    pendingRequest = null;
    return load();
  };
  const load = () => {
    let thisRequest;
    return pendingRequest || (thisRequest = pendingRequest = loader().catch((err) => {
      err = err instanceof Error ? err : new Error(String(err));
      if (userOnError) {
        return new Promise((resolve, reject) => {
          const userRetry = () => resolve(retry());
          const userFail = () => reject(err);
          userOnError(err, userRetry, userFail, retries + 1);
        });
      } else {
        throw err;
      }
    }).then((comp) => {
      if (thisRequest !== pendingRequest && pendingRequest) {
        return pendingRequest;
      }
      if (comp && (comp.__esModule || comp[Symbol.toStringTag] === "Module")) {
        comp = comp.default;
      }
      resolvedComp = comp;
      return comp;
    }));
  };
  return defineComponent({
    name: "AsyncComponentWrapper",
    __asyncLoader: load,
    __asyncHydrate(el, instance, hydrate) {
      const wasConnected = el.isConnected;
      let patched = false;
      (instance.bu || (instance.bu = [])).push(() => patched = true);
      const performHydrate = () => {
        if (patched) {
          return;
        }
        if (!el.parentNode || wasConnected && !el.isConnected) return;
        hydrate();
      };
      const doHydrate = hydrateStrategy ? () => {
        const teardown = hydrateStrategy(
          performHydrate,
          (cb) => forEachElement(el, cb)
        );
        if (teardown) {
          (instance.bum || (instance.bum = [])).push(teardown);
        }
      } : performHydrate;
      if (resolvedComp) {
        doHydrate();
      } else {
        load().then(() => !instance.isUnmounted && doHydrate());
      }
    },
    get __asyncResolved() {
      return resolvedComp;
    },
    setup() {
      const instance = currentInstance;
      markAsyncBoundary(instance);
      if (resolvedComp) {
        return () => createInnerComp(resolvedComp, instance);
      }
      const onError = (err) => {
        pendingRequest = null;
        handleError(
          err,
          instance,
          13,
          !errorComponent,
          true
        );
      };
      if (suspensible && instance.suspense || isInSSRComponentSetup) {
        return load().then((comp) => {
          return () => createInnerComp(comp, instance);
        }).catch((err) => {
          onError(err);
          return () => errorComponent ? createVNode(errorComponent, {
            error: err
          }) : null;
        });
      }
      const loaded = ref(false);
      const error = ref();
      const delayed = ref(!!delay);
      let timeoutTimer;
      let delayTimer;
      onScopeDispose(() => {
        if (timeoutTimer != null) clearTimeout(timeoutTimer);
        if (delayTimer != null) clearTimeout(delayTimer);
      });
      if (delay) {
        delayTimer = setTimeout(() => {
          if (instance.isUnmounted) return;
          delayed.value = false;
        }, delay);
      }
      if (timeout != null) {
        timeoutTimer = setTimeout(() => {
          if (instance.isUnmounted) return;
          if (!loaded.value && !error.value) {
            const err = new Error(
              `Async component timed out after ${timeout}ms.`
            );
            onError(err);
            error.value = err;
          }
        }, timeout);
      }
      load().then(() => {
        if (instance.isUnmounted) return;
        loaded.value = true;
        if (instance.parent && isKeepAlive(instance.parent.vnode)) {
          instance.parent.update();
        }
      }).catch((err) => {
        if (instance.isUnmounted) {
          pendingRequest = null;
          return;
        }
        onError(err);
        error.value = err;
      });
      return () => {
        if (loaded.value && resolvedComp) {
          return createInnerComp(resolvedComp, instance);
        } else if (error.value && errorComponent) {
          return createVNode(errorComponent, {
            error: error.value
          });
        } else if (loadingComponent && !delayed.value) {
          return createInnerComp(
            loadingComponent,
            instance
          );
        }
      };
    }
  });
}
function createInnerComp(comp, parent) {
  const { ref: ref2, props, children, ce } = parent.vnode;
  const vnode = createVNode(comp, props, children);
  vnode.ref = ref2;
  vnode.ce = ce;
  delete parent.vnode.ce;
  return vnode;
}

const isKeepAlive = (vnode) => vnode.type.__isKeepAlive;
function onActivated(hook, target) {
  registerKeepAliveHook(hook, "a", target);
}
function onDeactivated(hook, target) {
  registerKeepAliveHook(hook, "da", target);
}
function registerKeepAliveHook(hook, type, target = currentInstance) {
  const wrappedHook = hook.__wdc || (hook.__wdc = () => {
    let current = target;
    while (current) {
      if (current.isDeactivated) {
        return;
      }
      current = current.parent;
    }
    return hook();
  });
  injectHook(type, wrappedHook, target);
  if (target) {
    let current = target.parent;
    while (current && current.parent) {
      if (isKeepAlive(current.parent.vnode)) {
        injectToKeepAliveRoot(wrappedHook, type, target, current);
      }
      current = current.parent;
    }
  }
}
function injectToKeepAliveRoot(hook, type, target, keepAliveRoot) {
  const injected = injectHook(
    type,
    hook,
    keepAliveRoot,
    true
    /* prepend */
  );
  const removal = injectHook(
    "um",
    () => remove(keepAliveRoot[type], injected),
    target
  );
  removal.flags = 16;
}

function injectHook(type, hook, target = currentInstance, prepend = false) {
  if (target) {
    const hooks = target[type] || (target[type] = []);
    const wrappedHook = hook.__weh || (hook.__weh = (...args) => {
      pauseTracking();
      const reset = setCurrentInstance(target);
      const res = callWithAsyncErrorHandling(hook, target, type, args);
      reset();
      resetTracking();
      return res;
    });
    if (prepend) {
      hooks.unshift(wrappedHook);
    } else {
      hooks.push(wrappedHook);
    }
    return wrappedHook;
  }
}
const createHook = (lifecycle) => (hook, target = currentInstance) => {
  if (!isInSSRComponentSetup || lifecycle === "sp") {
    injectHook(lifecycle, (...args) => hook(...args), target);
  }
};
const onBeforeMount = createHook("bm");
const onMounted = createHook("m");
const onBeforeUpdate = createHook(
  "bu"
);
const onUpdated = createHook("u");
const onBeforeUnmount = createHook(
  "bum"
);
const onUnmounted = createHook("um");
const onServerPrefetch = createHook(
  "sp"
);
const onRenderTriggered = createHook("rtg");
const onRenderTracked = createHook("rtc");
function onErrorCaptured(hook, target = currentInstance) {
  injectHook("ec", hook, target);
}

const COMPONENTS = "components";
function resolveComponent(name, maybeSelfReference) {
  return resolveAsset(COMPONENTS, name, true, maybeSelfReference) || name;
}
const NULL_DYNAMIC_COMPONENT = /* @__PURE__ */ Symbol.for("v-ndc");
function resolveDynamicComponent(component) {
  if (isString(component)) {
    return resolveAsset(COMPONENTS, component, false) || component;
  } else {
    return component || NULL_DYNAMIC_COMPONENT;
  }
}
function resolveAsset(type, name, warnMissing = true, maybeSelfReference = false) {
  const instance = currentRenderingInstance || currentInstance;
  if (instance) {
    const Component = instance.type;
    {
      const selfName = getComponentName(
        Component,
        false
      );
      if (selfName && (selfName === name || selfName === camelize(name) || selfName === capitalize(camelize(name)))) {
        return Component;
      }
    }
    const res = (
      // local registration
      // check instance[type] first which is resolved for options API
      resolve(instance[type] || Component[type], name) || // global registration
      resolve(instance.appContext[type], name)
    );
    if (!res && maybeSelfReference) {
      return Component;
    }
    return res;
  }
}
function resolve(registry, name) {
  return registry && (registry[name] || registry[camelize(name)] || registry[capitalize(camelize(name))]);
}

function renderList(source, renderItem, cache, index) {
  let ret;
  const cached = cache;
  const sourceIsArray = isArray$1(source);
  if (sourceIsArray || isString(source)) {
    const sourceIsReactiveArray = sourceIsArray && isReactive(source);
    let needsWrap = false;
    let isReadonlySource = false;
    if (sourceIsReactiveArray) {
      needsWrap = !isShallow(source);
      isReadonlySource = isReadonly(source);
      source = shallowReadArray(source);
    }
    ret = new Array(source.length);
    for (let i = 0, l = source.length; i < l; i++) {
      ret[i] = renderItem(
        needsWrap ? isReadonlySource ? toReadonly(toReactive(source[i])) : toReactive(source[i]) : source[i],
        i,
        void 0,
        cached
      );
    }
  } else if (typeof source === "number") {
    if (!Number.isInteger(source) || source < 0) {
      ret = [];
    } else {
      ret = new Array(source);
      for (let i = 0; i < source; i++) {
        ret[i] = renderItem(i + 1, i, void 0, cached);
      }
    }
  } else if (isObject(source)) {
    if (source[Symbol.iterator]) {
      ret = Array.from(
        source,
        (item, i) => renderItem(item, i, void 0, cached)
      );
    } else {
      const keys = Object.keys(source);
      ret = new Array(keys.length);
      for (let i = 0, l = keys.length; i < l; i++) {
        const key = keys[i];
        ret[i] = renderItem(source[key], key, i, cached);
      }
    }
  } else {
    ret = [];
  }
  return ret;
}

function renderSlot(slots, name, props, fallback, noSlotted, branchKey) {
  if (props == null) props = {};
  if (currentRenderingInstance.ce || currentRenderingInstance.parent && isAsyncWrapper(currentRenderingInstance.parent) && currentRenderingInstance.parent.ce) {
    const slotProps = props;
    const hasProps = Object.keys(slotProps).length > 0;
    if (name !== "default") slotProps.name = name;
    return openBlock(), createBlock(
      Fragment,
      null,
      [createVNode("slot", slotProps, fallback)],
      hasProps ? -2 : 64
    );
  }
  let slot = slots[name];
  if (slot && slot._c) {
    slot._d = false;
  }
  const prevStackSize = blockStack.length;
  openBlock();
  let rendered;
  try {
    const validSlotContent = slot && ensureValidVNode(slot(props));
    const slotKey = props.key || branchKey || // slot content array of a dynamic conditional slot may have a branch
    // key attached in the `createSlots` helper, respect that
    validSlotContent && validSlotContent.key;
    rendered = createBlock(
      Fragment,
      {
        key: (slotKey && !isSymbol(slotKey) ? slotKey : `_${name}`) + // #7256 force differentiate fallback content from actual content
        (!validSlotContent && fallback ? "_fb" : "")
      },
      validSlotContent || (fallback ? fallback() : []),
      validSlotContent && slots._ === 1 ? 64 : -2
    );
  } catch (err) {
    for (let i = blockStack.length; i > prevStackSize; i--) closeBlock();
    throw err;
  } finally {
    if (slot && slot._c) {
      slot._d = true;
    }
  }
  if (rendered.scopeId) {
    rendered.slotScopeIds = [rendered.scopeId + "-s"];
  }
  return rendered;
}
function ensureValidVNode(vnodes) {
  return vnodes.some((child) => {
    if (!isVNode(child)) return true;
    if (child.type === Comment) return false;
    if (child.type === Fragment && !ensureValidVNode(child.children))
      return false;
    return true;
  }) ? vnodes : null;
}

const getPublicInstance = (i) => {
  if (!i) return null;
  if (isStatefulComponent(i)) return getComponentPublicInstance(i);
  return getPublicInstance(i.parent);
};
const publicPropertiesMap = (
  // Move PURE marker to new line to workaround compiler discarding it
  // due to type annotation
  /* @__PURE__ */ extend(/* @__PURE__ */ Object.create(null), {
    $: (i) => i,
    $el: (i) => i.vnode.el,
    $data: (i) => i.data,
    $props: (i) => i.props,
    $attrs: (i) => i.attrs,
    $slots: (i) => i.slots,
    $refs: (i) => i.refs,
    $parent: (i) => getPublicInstance(i.parent),
    $root: (i) => getPublicInstance(i.root),
    $host: (i) => i.ce,
    $emit: (i) => i.emit,
    $options: (i) => resolveMergedOptions(i) ,
    $forceUpdate: (i) => i.f || (i.f = () => {
      queueJob(i.update);
    }),
    $nextTick: (i) => i.n || (i.n = nextTick.bind(i.proxy)),
    $watch: (i) => instanceWatch.bind(i) 
  })
);
const hasSetupBinding = (state, key) => state !== EMPTY_OBJ && !state.__isScriptSetup && hasOwn(state, key);
const PublicInstanceProxyHandlers = {
  get({ _: instance }, key) {
    if (key === "__v_skip") {
      return true;
    }
    const { ctx, setupState, data, props, accessCache, type, appContext } = instance;
    if (key[0] !== "$") {
      const n = accessCache[key];
      if (n !== void 0) {
        switch (n) {
          case 1 /* SETUP */:
            return setupState[key];
          case 2 /* DATA */:
            return data[key];
          case 4 /* CONTEXT */:
            return ctx[key];
          case 3 /* PROPS */:
            return props[key];
        }
      } else if (hasSetupBinding(setupState, key)) {
        accessCache[key] = 1 /* SETUP */;
        return setupState[key];
      } else if (data !== EMPTY_OBJ && hasOwn(data, key)) {
        accessCache[key] = 2 /* DATA */;
        return data[key];
      } else if (hasOwn(props, key)) {
        accessCache[key] = 3 /* PROPS */;
        return props[key];
      } else if (ctx !== EMPTY_OBJ && hasOwn(ctx, key)) {
        accessCache[key] = 4 /* CONTEXT */;
        return ctx[key];
      } else if (shouldCacheAccess) {
        accessCache[key] = 0 /* OTHER */;
      }
    }
    const publicGetter = publicPropertiesMap[key];
    let cssModule, globalProperties;
    if (publicGetter) {
      if (key === "$attrs") {
        track(instance.attrs, "get", "");
      }
      return publicGetter(instance);
    } else if (
      // css module (injected by vue-loader)
      (cssModule = type.__cssModules) && (cssModule = cssModule[key])
    ) {
      return cssModule;
    } else if (ctx !== EMPTY_OBJ && hasOwn(ctx, key)) {
      accessCache[key] = 4 /* CONTEXT */;
      return ctx[key];
    } else if (
      // global properties
      globalProperties = appContext.config.globalProperties, hasOwn(globalProperties, key)
    ) {
      {
        return globalProperties[key];
      }
    } else ;
  },
  set({ _: instance }, key, value) {
    const { data, setupState, ctx } = instance;
    if (hasSetupBinding(setupState, key)) {
      setupState[key] = value;
      return true;
    } else if (data !== EMPTY_OBJ && hasOwn(data, key)) {
      data[key] = value;
      return true;
    } else if (hasOwn(instance.props, key)) {
      return false;
    }
    if (key[0] === "$" && key.slice(1) in instance) {
      return false;
    } else {
      {
        ctx[key] = value;
      }
    }
    return true;
  },
  has({
    _: { data, setupState, accessCache, ctx, appContext, props, type }
  }, key) {
    let cssModules;
    return !!(accessCache[key] || data !== EMPTY_OBJ && key[0] !== "$" && hasOwn(data, key) || hasSetupBinding(setupState, key) || hasOwn(props, key) || hasOwn(ctx, key) || hasOwn(publicPropertiesMap, key) || hasOwn(appContext.config.globalProperties, key) || (cssModules = type.__cssModules) && cssModules[key]);
  },
  defineProperty(target, key, descriptor) {
    if (descriptor.get != null) {
      target._.accessCache[key] = 0;
    } else if (hasOwn(descriptor, "value")) {
      this.set(target, key, descriptor.value, null);
    }
    return Reflect.defineProperty(target, key, descriptor);
  }
};
function normalizePropsOrEmits(props) {
  return isArray$1(props) ? props.reduce(
    (normalized, p) => (normalized[p] = null, normalized),
    {}
  ) : props;
}
let shouldCacheAccess = true;
function applyOptions(instance) {
  const options = resolveMergedOptions(instance);
  const publicThis = instance.proxy;
  const ctx = instance.ctx;
  shouldCacheAccess = false;
  if (options.beforeCreate) {
    callHook$1(options.beforeCreate, instance, "bc");
  }
  const {
    // state
    data: dataOptions,
    computed: computedOptions,
    methods,
    watch: watchOptions,
    provide: provideOptions,
    inject: injectOptions,
    // lifecycle
    created,
    beforeMount,
    mounted,
    beforeUpdate,
    updated,
    activated,
    deactivated,
    beforeDestroy,
    beforeUnmount,
    destroyed,
    unmounted,
    render,
    renderTracked,
    renderTriggered,
    errorCaptured,
    serverPrefetch,
    // public API
    expose,
    inheritAttrs,
    // assets
    components,
    directives,
    filters
  } = options;
  const checkDuplicateProperties = null;
  if (injectOptions) {
    resolveInjections(injectOptions, ctx, checkDuplicateProperties);
  }
  if (methods) {
    for (const key in methods) {
      const methodHandler = methods[key];
      if (isFunction(methodHandler)) {
        {
          ctx[key] = methodHandler.bind(publicThis);
        }
      }
    }
  }
  if (dataOptions) {
    const data = dataOptions.call(publicThis, publicThis);
    if (!isObject(data)) ; else {
      instance.data = reactive(data);
    }
  }
  shouldCacheAccess = true;
  if (computedOptions) {
    for (const key in computedOptions) {
      const opt = computedOptions[key];
      const get = isFunction(opt) ? opt.bind(publicThis, publicThis) : isFunction(opt.get) ? opt.get.bind(publicThis, publicThis) : NOOP;
      const set = !isFunction(opt) && isFunction(opt.set) ? opt.set.bind(publicThis) : NOOP;
      const c = computed({
        get,
        set
      });
      Object.defineProperty(ctx, key, {
        enumerable: true,
        configurable: true,
        get: () => c.value,
        set: (v) => c.value = v
      });
    }
  }
  if (watchOptions) {
    for (const key in watchOptions) {
      createWatcher(watchOptions[key], ctx, publicThis, key);
    }
  }
  if (provideOptions) {
    const provides = isFunction(provideOptions) ? provideOptions.call(publicThis) : provideOptions;
    Reflect.ownKeys(provides).forEach((key) => {
      provide(key, provides[key]);
    });
  }
  if (created) {
    callHook$1(created, instance, "c");
  }
  function registerLifecycleHook(register, hook) {
    if (isArray$1(hook)) {
      hook.forEach((_hook) => register(_hook.bind(publicThis)));
    } else if (hook) {
      register(hook.bind(publicThis));
    }
  }
  registerLifecycleHook(onBeforeMount, beforeMount);
  registerLifecycleHook(onMounted, mounted);
  registerLifecycleHook(onBeforeUpdate, beforeUpdate);
  registerLifecycleHook(onUpdated, updated);
  registerLifecycleHook(onActivated, activated);
  registerLifecycleHook(onDeactivated, deactivated);
  registerLifecycleHook(onErrorCaptured, errorCaptured);
  registerLifecycleHook(onRenderTracked, renderTracked);
  registerLifecycleHook(onRenderTriggered, renderTriggered);
  registerLifecycleHook(onBeforeUnmount, beforeUnmount);
  registerLifecycleHook(onUnmounted, unmounted);
  registerLifecycleHook(onServerPrefetch, serverPrefetch);
  if (isArray$1(expose)) {
    if (expose.length) {
      const exposed = instance.exposed || (instance.exposed = {});
      expose.forEach((key) => {
        Object.defineProperty(exposed, key, {
          get: () => publicThis[key],
          set: (val) => publicThis[key] = val,
          enumerable: true
        });
      });
    } else if (!instance.exposed) {
      instance.exposed = {};
    }
  }
  if (render && instance.render === NOOP) {
    instance.render = render;
  }
  if (inheritAttrs != null) {
    instance.inheritAttrs = inheritAttrs;
  }
  if (components) instance.components = components;
  if (directives) instance.directives = directives;
  if (serverPrefetch) {
    markAsyncBoundary(instance);
  }
}
function resolveInjections(injectOptions, ctx, checkDuplicateProperties = NOOP) {
  if (isArray$1(injectOptions)) {
    injectOptions = normalizeInject(injectOptions);
  }
  for (const key in injectOptions) {
    const opt = injectOptions[key];
    let injected;
    if (isObject(opt)) {
      if ("default" in opt) {
        injected = inject(
          opt.from || key,
          opt.default,
          true
        );
      } else {
        injected = inject(opt.from || key);
      }
    } else {
      injected = inject(opt);
    }
    if (isRef(injected)) {
      Object.defineProperty(ctx, key, {
        enumerable: true,
        configurable: true,
        get: () => injected.value,
        set: (v) => injected.value = v
      });
    } else {
      ctx[key] = injected;
    }
  }
}
function callHook$1(hook, instance, type) {
  callWithAsyncErrorHandling(
    isArray$1(hook) ? hook.map((h) => h.bind(instance.proxy)) : hook.bind(instance.proxy),
    instance,
    type
  );
}
function createWatcher(raw, ctx, publicThis, key) {
  let getter = key.includes(".") ? createPathGetter(publicThis, key) : () => publicThis[key];
  if (isString(raw)) {
    const handler = ctx[raw];
    if (isFunction(handler)) {
      {
        watch(getter, handler);
      }
    }
  } else if (isFunction(raw)) {
    {
      watch(getter, raw.bind(publicThis));
    }
  } else if (isObject(raw)) {
    if (isArray$1(raw)) {
      raw.forEach((r) => createWatcher(r, ctx, publicThis, key));
    } else {
      const handler = isFunction(raw.handler) ? raw.handler.bind(publicThis) : ctx[raw.handler];
      if (isFunction(handler)) {
        watch(getter, handler, raw);
      }
    }
  } else ;
}
function resolveMergedOptions(instance) {
  const base = instance.type;
  const { mixins, extends: extendsOptions } = base;
  const {
    mixins: globalMixins,
    optionsCache: cache,
    config: { optionMergeStrategies }
  } = instance.appContext;
  const cached = cache.get(base);
  let resolved;
  if (cached) {
    resolved = cached;
  } else if (!globalMixins.length && !mixins && !extendsOptions) {
    {
      resolved = base;
    }
  } else {
    resolved = {};
    if (globalMixins.length) {
      globalMixins.forEach(
        (m) => mergeOptions$1(resolved, m, optionMergeStrategies, true)
      );
    }
    mergeOptions$1(resolved, base, optionMergeStrategies);
  }
  if (isObject(base)) {
    cache.set(base, resolved);
  }
  return resolved;
}
function mergeOptions$1(to, from, strats, asMixin = false) {
  const { mixins, extends: extendsOptions } = from;
  if (extendsOptions) {
    mergeOptions$1(to, extendsOptions, strats, true);
  }
  if (mixins) {
    mixins.forEach(
      (m) => mergeOptions$1(to, m, strats, true)
    );
  }
  for (const key in from) {
    if (asMixin && key === "expose") ; else {
      const strat = internalOptionMergeStrats[key] || strats && strats[key];
      to[key] = strat ? strat(to[key], from[key]) : from[key];
    }
  }
  return to;
}
const internalOptionMergeStrats = {
  data: mergeDataFn,
  props: mergeEmitsOrPropsOptions,
  emits: mergeEmitsOrPropsOptions,
  // objects
  methods: mergeObjectOptions,
  computed: mergeObjectOptions,
  // lifecycle
  beforeCreate: mergeAsArray,
  created: mergeAsArray,
  beforeMount: mergeAsArray,
  mounted: mergeAsArray,
  beforeUpdate: mergeAsArray,
  updated: mergeAsArray,
  beforeDestroy: mergeAsArray,
  beforeUnmount: mergeAsArray,
  destroyed: mergeAsArray,
  unmounted: mergeAsArray,
  activated: mergeAsArray,
  deactivated: mergeAsArray,
  errorCaptured: mergeAsArray,
  serverPrefetch: mergeAsArray,
  // assets
  components: mergeObjectOptions,
  directives: mergeObjectOptions,
  // watch
  watch: mergeWatchOptions,
  // provide / inject
  provide: mergeDataFn,
  inject: mergeInject
};
function mergeDataFn(to, from) {
  if (!from) {
    return to;
  }
  if (!to) {
    return from;
  }
  return function mergedDataFn() {
    return (extend)(
      isFunction(to) ? to.call(this, this) : to,
      isFunction(from) ? from.call(this, this) : from
    );
  };
}
function mergeInject(to, from) {
  return mergeObjectOptions(normalizeInject(to), normalizeInject(from));
}
function normalizeInject(raw) {
  if (isArray$1(raw)) {
    const res = {};
    for (let i = 0; i < raw.length; i++) {
      res[raw[i]] = raw[i];
    }
    return res;
  }
  return raw;
}
function mergeAsArray(to, from) {
  return to ? [...new Set([].concat(to, from))] : from;
}
function mergeObjectOptions(to, from) {
  return to ? extend(/* @__PURE__ */ Object.create(null), to, from) : from;
}
function mergeEmitsOrPropsOptions(to, from) {
  if (to) {
    if (isArray$1(to) && isArray$1(from)) {
      return [.../* @__PURE__ */ new Set([...to, ...from])];
    }
    return extend(
      /* @__PURE__ */ Object.create(null),
      normalizePropsOrEmits(to),
      normalizePropsOrEmits(from != null ? from : {})
    );
  } else {
    return from;
  }
}
function mergeWatchOptions(to, from) {
  if (!to) return from;
  if (!from) return to;
  const merged = extend(/* @__PURE__ */ Object.create(null), to);
  for (const key in from) {
    merged[key] = mergeAsArray(to[key], from[key]);
  }
  return merged;
}

function createAppContext() {
  return {
    app: null,
    config: {
      isNativeTag: NO,
      performance: false,
      globalProperties: {},
      optionMergeStrategies: {},
      errorHandler: void 0,
      warnHandler: void 0,
      compilerOptions: {}
    },
    mixins: [],
    components: {},
    directives: {},
    provides: /* @__PURE__ */ Object.create(null),
    optionsCache: /* @__PURE__ */ new WeakMap(),
    propsCache: /* @__PURE__ */ new WeakMap(),
    emitsCache: /* @__PURE__ */ new WeakMap()
  };
}
let uid$1 = 0;
function createAppAPI(render, hydrate) {
  return function createApp(rootComponent, rootProps = null) {
    if (!isFunction(rootComponent)) {
      rootComponent = extend({}, rootComponent);
    }
    if (rootProps != null && !isObject(rootProps)) {
      rootProps = null;
    }
    const context = createAppContext();
    const installedPlugins = /* @__PURE__ */ new WeakSet();
    const pluginCleanupFns = [];
    let isMounted = false;
    const app = context.app = {
      _uid: uid$1++,
      _component: rootComponent,
      _props: rootProps,
      _container: null,
      _context: context,
      _instance: null,
      version,
      get config() {
        return context.config;
      },
      set config(v) {
      },
      use(plugin, ...options) {
        if (installedPlugins.has(plugin)) ; else if (plugin && isFunction(plugin.install)) {
          installedPlugins.add(plugin);
          plugin.install(app, ...options);
        } else if (isFunction(plugin)) {
          installedPlugins.add(plugin);
          plugin(app, ...options);
        } else ;
        return app;
      },
      mixin(mixin) {
        {
          if (!context.mixins.includes(mixin)) {
            context.mixins.push(mixin);
          }
        }
        return app;
      },
      component(name, component) {
        if (!component) {
          return context.components[name];
        }
        context.components[name] = component;
        return app;
      },
      directive(name, directive) {
        if (!directive) {
          return context.directives[name];
        }
        context.directives[name] = directive;
        return app;
      },
      mount(rootContainer, isHydrate, namespace) {
        if (!isMounted) {
          const vnode = app._ceVNode || createVNode(rootComponent, rootProps);
          vnode.appContext = context;
          if (namespace === true) {
            namespace = "svg";
          } else if (namespace === false) {
            namespace = void 0;
          }
          {
            render(vnode, rootContainer, namespace);
          }
          isMounted = true;
          app._container = rootContainer;
          rootContainer.__vue_app__ = app;
          return getComponentPublicInstance(vnode.component);
        }
      },
      onUnmount(cleanupFn) {
        pluginCleanupFns.push(cleanupFn);
      },
      unmount() {
        if (isMounted) {
          callWithAsyncErrorHandling(
            pluginCleanupFns,
            app._instance,
            16
          );
          render(null, app._container);
          delete app._container.__vue_app__;
        }
      },
      provide(key, value) {
        context.provides[key] = value;
        return app;
      },
      runWithContext(fn) {
        const lastApp = currentApp;
        currentApp = app;
        try {
          return fn();
        } finally {
          currentApp = lastApp;
        }
      }
    };
    return app;
  };
}
let currentApp = null;
const getModelModifiers = (props, modelName) => {
  return modelName === "modelValue" || modelName === "model-value" ? props.modelModifiers : props[`${modelName}Modifiers`] || props[`${camelize(modelName)}Modifiers`] || props[`${hyphenate(modelName)}Modifiers`];
};

function emit(instance, event, ...rawArgs) {
  if (instance.isUnmounted) return;
  const props = instance.vnode.props || EMPTY_OBJ;
  let args = rawArgs;
  const isModelListener = event.startsWith("update:");
  const modifiers = isModelListener && getModelModifiers(props, event.slice(7));
  if (modifiers) {
    if (modifiers.trim) {
      args = rawArgs.map((a) => isString(a) ? a.trim() : a);
    }
    if (modifiers.number) {
      args = args.map(looseToNumber);
    }
  }
  let handlerName;
  let handler = props[handlerName = toHandlerKey(event)] || // also try camelCase event handler (#2249)
  props[handlerName = toHandlerKey(camelize(event))];
  if (!handler && isModelListener) {
    handler = props[handlerName = toHandlerKey(hyphenate(event))];
  }
  if (handler) {
    callWithAsyncErrorHandling(
      handler,
      instance,
      6,
      args
    );
  }
  const onceHandler = props[handlerName + `Once`];
  if (onceHandler) {
    if (!instance.emitted) {
      instance.emitted = {};
    } else if (instance.emitted[handlerName]) {
      return;
    }
    instance.emitted[handlerName] = true;
    callWithAsyncErrorHandling(
      onceHandler,
      instance,
      6,
      args
    );
  }
}
const mixinEmitsCache = /* @__PURE__ */ new WeakMap();
function normalizeEmitsOptions(comp, appContext, asMixin = false) {
  const cache = asMixin ? mixinEmitsCache : appContext.emitsCache;
  const cached = cache.get(comp);
  if (cached !== void 0) {
    return cached;
  }
  const raw = comp.emits;
  let normalized = {};
  let hasExtends = false;
  if (!isFunction(comp)) {
    const extendEmits = (raw2) => {
      const normalizedFromExtend = normalizeEmitsOptions(raw2, appContext, true);
      if (normalizedFromExtend) {
        hasExtends = true;
        extend(normalized, normalizedFromExtend);
      }
    };
    if (!asMixin && appContext.mixins.length) {
      appContext.mixins.forEach(extendEmits);
    }
    if (comp.extends) {
      extendEmits(comp.extends);
    }
    if (comp.mixins) {
      comp.mixins.forEach(extendEmits);
    }
  }
  if (!raw && !hasExtends) {
    if (isObject(comp)) {
      cache.set(comp, null);
    }
    return null;
  }
  if (isArray$1(raw)) {
    raw.forEach((key) => normalized[key] = null);
  } else {
    extend(normalized, raw);
  }
  if (isObject(comp)) {
    cache.set(comp, normalized);
  }
  return normalized;
}
function isEmitListener(options, key) {
  if (!options || !isOn(key)) {
    return false;
  }
  key = key.slice(2);
  key = key === "Once" ? key : key.replace(/Once$/, "");
  return hasOwn(options, key[0].toLowerCase() + key.slice(1)) || hasOwn(options, hyphenate(key)) || hasOwn(options, key);
}
function markAttrsAccessed() {
}
function renderComponentRoot(instance) {
  const {
    type: Component,
    vnode,
    proxy,
    withProxy,
    propsOptions: [propsOptions],
    slots,
    attrs,
    emit,
    render,
    renderCache,
    props,
    data,
    setupState,
    ctx,
    inheritAttrs
  } = instance;
  const prev = setCurrentRenderingInstance(instance);
  let result;
  let fallthroughAttrs;
  try {
    if (vnode.shapeFlag & 4) {
      const proxyToUse = withProxy || proxy;
      const thisProxy = !!("production" !== "production") && setupState.__isScriptSetup ? new Proxy(proxyToUse, {
        get(target, key, receiver) {
          warn$1(
            `Property '${String(
              key
            )}' was accessed via 'this'. Avoid using 'this' in templates.`
          );
          return Reflect.get(target, key, receiver);
        }
      }) : proxyToUse;
      result = normalizeVNode(
        render.call(
          thisProxy,
          proxyToUse,
          renderCache,
          !!("production" !== "production") ? shallowReadonly(props) : props,
          setupState,
          data,
          ctx
        )
      );
      fallthroughAttrs = attrs;
    } else {
      const render2 = Component;
      if (!!("production" !== "production") && attrs === props) ;
      result = normalizeVNode(
        render2.length > 1 ? render2(
          !!("production" !== "production") ? shallowReadonly(props) : props,
          !!("production" !== "production") ? {
            get attrs() {
              markAttrsAccessed();
              return shallowReadonly(attrs);
            },
            slots,
            emit
          } : { attrs, slots, emit }
        ) : render2(
          !!("production" !== "production") ? shallowReadonly(props) : props,
          null
        )
      );
      fallthroughAttrs = Component.props ? attrs : getFunctionalFallthrough(attrs);
    }
  } catch (err) {
    blockStack.length = 0;
    handleError(err, instance, 1);
    result = createVNode(Comment);
  }
  let root = result;
  if (fallthroughAttrs && inheritAttrs !== false) {
    const keys = Object.keys(fallthroughAttrs);
    const { shapeFlag } = root;
    if (keys.length) {
      if (shapeFlag & (1 | 6)) {
        if (propsOptions && keys.some(isModelListener)) {
          fallthroughAttrs = filterModelListeners(
            fallthroughAttrs,
            propsOptions
          );
        }
        root = cloneVNode(root, fallthroughAttrs, false, true);
      }
    }
  }
  if (vnode.dirs) {
    root = cloneVNode(root, null, false, true);
    root.dirs = root.dirs ? root.dirs.concat(vnode.dirs) : vnode.dirs;
  }
  if (vnode.transition) {
    const child = isTeleport(root.type) ? getInnerChild$1(root) || root : root;
    setTransitionHooks(child, vnode.transition);
  }
  {
    result = root;
  }
  setCurrentRenderingInstance(prev);
  return result;
}
function filterSingleRoot(children, recurse = true) {
  let singleRoot;
  for (let i = 0; i < children.length; i++) {
    const child = children[i];
    if (isVNode(child)) {
      if (child.type !== Comment || child.children === "v-if") {
        if (singleRoot) {
          return;
        } else {
          singleRoot = child;
        }
      }
    } else {
      return;
    }
  }
  return singleRoot;
}
const getFunctionalFallthrough = (attrs) => {
  let res;
  for (const key in attrs) {
    if (key === "class" || key === "style" || isOn(key)) {
      (res || (res = {}))[key] = attrs[key];
    }
  }
  return res;
};
const filterModelListeners = (attrs, props) => {
  const res = {};
  for (const key in attrs) {
    if (!isModelListener(key) || !(key.slice(9) in props)) {
      res[key] = attrs[key];
    }
  }
  return res;
};
function shouldUpdateComponent(prevVNode, nextVNode, optimized) {
  const { props: prevProps, children: prevChildren, component } = prevVNode;
  const { props: nextProps, children: nextChildren, patchFlag } = nextVNode;
  const emits = component.emitsOptions;
  if (nextVNode.dirs || nextVNode.transition) {
    return true;
  }
  if (optimized && patchFlag >= 0) {
    if (patchFlag & 1024) {
      return true;
    }
    if (patchFlag & 16) {
      if (!prevProps) {
        return !!nextProps;
      }
      return hasPropsChanged(prevProps, nextProps, emits);
    } else if (patchFlag & 8) {
      const dynamicProps = nextVNode.dynamicProps;
      for (let i = 0; i < dynamicProps.length; i++) {
        const key = dynamicProps[i];
        if (hasPropValueChanged(nextProps, prevProps, key) && !isEmitListener(emits, key)) {
          return true;
        }
      }
    }
  } else {
    if (prevChildren || nextChildren) {
      if (!nextChildren || !nextChildren.$stable) {
        return true;
      }
    }
    if (prevProps === nextProps) {
      return false;
    }
    if (!prevProps) {
      return !!nextProps;
    }
    if (!nextProps) {
      return true;
    }
    return hasPropsChanged(prevProps, nextProps, emits);
  }
  return false;
}
function hasPropsChanged(prevProps, nextProps, emitsOptions) {
  const nextKeys = Object.keys(nextProps);
  if (nextKeys.length !== Object.keys(prevProps).length) {
    return true;
  }
  for (let i = 0; i < nextKeys.length; i++) {
    const key = nextKeys[i];
    if (!hasOwn(prevProps, key) || hasPropValueChanged(nextProps, prevProps, key) && !isEmitListener(emitsOptions, key)) {
      return true;
    }
  }
  return false;
}
function hasPropValueChanged(nextProps, prevProps, key) {
  const nextProp = nextProps[key];
  const prevProp = prevProps[key];
  if (key === "style" && isObject(nextProp) && isObject(prevProp)) {
    return !looseEqual(nextProp, prevProp);
  }
  return nextProp !== prevProp;
}
function updateHOCHostEl({ vnode, parent, suspense }, el) {
  while (parent) {
    const root = parent.subTree;
    if (root.suspense && root.suspense.activeBranch === vnode) {
      root.suspense.vnode.el = root.el = el;
      vnode = root;
    }
    if (root === vnode) {
      (vnode = parent.vnode).el = el;
      parent = parent.parent;
    } else {
      break;
    }
  }
  if (suspense && suspense.activeBranch === vnode) {
    suspense.vnode.el = el;
  }
}

const internalObjectProto = {};
const createInternalObject = () => Object.create(internalObjectProto);
const isInternalObject = (obj) => Object.getPrototypeOf(obj) === internalObjectProto;

function initProps(instance, rawProps, isStateful, isSSR = false) {
  const props = {};
  const attrs = createInternalObject();
  instance.propsDefaults = /* @__PURE__ */ Object.create(null);
  setFullProps(instance, rawProps, props, attrs);
  for (const key in instance.propsOptions[0]) {
    if (!(key in props)) {
      props[key] = void 0;
    }
  }
  if (isStateful) {
    instance.props = isSSR ? props : shallowReactive(props);
  } else {
    if (!instance.type.props) {
      instance.props = attrs;
    } else {
      instance.props = props;
    }
  }
  instance.attrs = attrs;
}
function updateProps(instance, rawProps, rawPrevProps, optimized) {
  const {
    props,
    attrs,
    vnode: { patchFlag }
  } = instance;
  const rawCurrentProps = toRaw(props);
  const [options] = instance.propsOptions;
  let hasAttrsChanged = false;
  if (
    // always force full diff in dev
    // - #1942 if hmr is enabled with sfc component
    // - vite#872 non-sfc component used by sfc component
    (optimized || patchFlag > 0) && !(patchFlag & 16)
  ) {
    if (patchFlag & 8) {
      const propsToUpdate = instance.vnode.dynamicProps;
      for (let i = 0; i < propsToUpdate.length; i++) {
        let key = propsToUpdate[i];
        if (isEmitListener(instance.emitsOptions, key)) {
          continue;
        }
        const value = rawProps[key];
        if (options) {
          if (hasOwn(attrs, key)) {
            if (value !== attrs[key]) {
              attrs[key] = value;
              hasAttrsChanged = true;
            }
          } else {
            const camelizedKey = camelize(key);
            props[camelizedKey] = resolvePropValue(
              options,
              rawCurrentProps,
              camelizedKey,
              value,
              instance,
              false
            );
          }
        } else {
          if (value !== attrs[key]) {
            attrs[key] = value;
            hasAttrsChanged = true;
          }
        }
      }
    }
  } else {
    if (setFullProps(instance, rawProps, props, attrs)) {
      hasAttrsChanged = true;
    }
    let kebabKey;
    for (const key in rawCurrentProps) {
      if (!rawProps || // for camelCase
      !hasOwn(rawProps, key) && // it's possible the original props was passed in as kebab-case
      // and converted to camelCase (#955)
      ((kebabKey = hyphenate(key)) === key || !hasOwn(rawProps, kebabKey))) {
        if (options) {
          if (rawPrevProps && // for camelCase
          (rawPrevProps[key] !== void 0 || // for kebab-case
          rawPrevProps[kebabKey] !== void 0)) {
            props[key] = resolvePropValue(
              options,
              rawCurrentProps,
              key,
              void 0,
              instance,
              true
            );
          }
        } else {
          delete props[key];
        }
      }
    }
    if (attrs !== rawCurrentProps) {
      for (const key in attrs) {
        if (!rawProps || !hasOwn(rawProps, key) && true) {
          delete attrs[key];
          hasAttrsChanged = true;
        }
      }
    }
  }
  if (hasAttrsChanged) {
    trigger(instance.attrs, "set", "");
  }
}
function setFullProps(instance, rawProps, props, attrs) {
  const [options, needCastKeys] = instance.propsOptions;
  let hasAttrsChanged = false;
  let rawCastValues;
  if (rawProps) {
    for (let key in rawProps) {
      if (isReservedProp(key)) {
        continue;
      }
      const value = rawProps[key];
      let camelKey;
      if (options && hasOwn(options, camelKey = camelize(key))) {
        if (!needCastKeys || !needCastKeys.includes(camelKey)) {
          props[camelKey] = value;
        } else {
          (rawCastValues || (rawCastValues = {}))[camelKey] = value;
        }
      } else if (!isEmitListener(instance.emitsOptions, key)) {
        if (!(key in attrs) || value !== attrs[key]) {
          attrs[key] = value;
          hasAttrsChanged = true;
        }
      }
    }
  }
  if (needCastKeys) {
    const rawCurrentProps = toRaw(props);
    const castValues = rawCastValues || EMPTY_OBJ;
    for (let i = 0; i < needCastKeys.length; i++) {
      const key = needCastKeys[i];
      props[key] = resolvePropValue(
        options,
        rawCurrentProps,
        key,
        castValues[key],
        instance,
        !hasOwn(castValues, key)
      );
    }
  }
  return hasAttrsChanged;
}
function resolvePropValue(options, props, key, value, instance, isAbsent) {
  const opt = options[key];
  if (opt != null) {
    const hasDefault = hasOwn(opt, "default");
    if (hasDefault && value === void 0) {
      const defaultValue = opt.default;
      if (opt.type !== Function && !opt.skipFactory && isFunction(defaultValue)) {
        const { propsDefaults } = instance;
        if (key in propsDefaults) {
          value = propsDefaults[key];
        } else {
          const reset = setCurrentInstance(instance);
          value = propsDefaults[key] = defaultValue.call(
            null,
            props
          );
          reset();
        }
      } else {
        value = defaultValue;
      }
      if (instance.ce) {
        instance.ce._setProp(key, value);
      }
    }
    if (opt[0 /* shouldCast */]) {
      if (isAbsent && !hasDefault) {
        value = false;
      } else if (opt[1 /* shouldCastTrue */] && (value === "" || value === hyphenate(key))) {
        value = true;
      }
    }
  }
  return value;
}
const mixinPropsCache = /* @__PURE__ */ new WeakMap();
function normalizePropsOptions(comp, appContext, asMixin = false) {
  const cache = asMixin ? mixinPropsCache : appContext.propsCache;
  const cached = cache.get(comp);
  if (cached) {
    return cached;
  }
  const raw = comp.props;
  const normalized = {};
  const needCastKeys = [];
  let hasExtends = false;
  if (!isFunction(comp)) {
    const extendProps = (raw2) => {
      hasExtends = true;
      const [props, keys] = normalizePropsOptions(raw2, appContext, true);
      extend(normalized, props);
      if (keys) needCastKeys.push(...keys);
    };
    if (!asMixin && appContext.mixins.length) {
      appContext.mixins.forEach(extendProps);
    }
    if (comp.extends) {
      extendProps(comp.extends);
    }
    if (comp.mixins) {
      comp.mixins.forEach(extendProps);
    }
  }
  if (!raw && !hasExtends) {
    if (isObject(comp)) {
      cache.set(comp, EMPTY_ARR);
    }
    return EMPTY_ARR;
  }
  if (isArray$1(raw)) {
    for (let i = 0; i < raw.length; i++) {
      const normalizedKey = camelize(raw[i]);
      if (validatePropName(normalizedKey)) {
        normalized[normalizedKey] = EMPTY_OBJ;
      }
    }
  } else if (raw) {
    for (const key in raw) {
      const normalizedKey = camelize(key);
      if (validatePropName(normalizedKey)) {
        const opt = raw[key];
        const prop = normalized[normalizedKey] = isArray$1(opt) || isFunction(opt) ? { type: opt } : extend({}, opt);
        const propType = prop.type;
        let shouldCast = false;
        let shouldCastTrue = true;
        if (isArray$1(propType)) {
          for (let index = 0; index < propType.length; ++index) {
            const type = propType[index];
            const typeName = isFunction(type) && type.name;
            if (typeName === "Boolean") {
              shouldCast = true;
              break;
            } else if (typeName === "String") {
              shouldCastTrue = false;
            }
          }
        } else {
          shouldCast = isFunction(propType) && propType.name === "Boolean";
        }
        prop[0 /* shouldCast */] = shouldCast;
        prop[1 /* shouldCastTrue */] = shouldCastTrue;
        if (shouldCast || hasOwn(prop, "default")) {
          needCastKeys.push(normalizedKey);
        }
      }
    }
  }
  const res = [normalized, needCastKeys];
  if (isObject(comp)) {
    cache.set(comp, res);
  }
  return res;
}
function validatePropName(key) {
  if (key[0] !== "$" && !isReservedProp(key)) {
    return true;
  }
  return false;
}

const isInternalKey = (key) => key === "_" || key === "_ctx" || key === "$stable";
const normalizeSlotValue = (value) => isArray$1(value) ? value.map(normalizeVNode) : [normalizeVNode(value)];
const normalizeSlot$1 = (key, rawSlot, ctx) => {
  if (rawSlot._n) {
    return rawSlot;
  }
  const normalized = withCtx((...args) => {
    if (!!("production" !== "production") && currentInstance && !(ctx === null && currentRenderingInstance) && !(ctx && ctx.root !== currentInstance.root)) ;
    return normalizeSlotValue(rawSlot(...args));
  }, ctx);
  normalized._c = false;
  return normalized;
};
const normalizeObjectSlots = (rawSlots, slots, instance) => {
  const ctx = rawSlots._ctx;
  for (const key in rawSlots) {
    if (isInternalKey(key)) continue;
    const value = rawSlots[key];
    if (isFunction(value)) {
      slots[key] = normalizeSlot$1(key, value, ctx);
    } else if (value != null) {
      const normalized = normalizeSlotValue(value);
      slots[key] = () => normalized;
    }
  }
};
const normalizeVNodeSlots = (instance, children) => {
  const normalized = normalizeSlotValue(children);
  instance.slots.default = () => normalized;
};
const assignSlots = (slots, children, optimized) => {
  for (const key in children) {
    if (optimized || !isInternalKey(key)) {
      slots[key] = children[key];
    }
  }
};
const initSlots = (instance, children, optimized) => {
  const slots = instance.slots = createInternalObject();
  if (instance.vnode.shapeFlag & 32) {
    const type = children._;
    if (type) {
      assignSlots(slots, children, optimized);
      if (optimized) {
        def(slots, "_", type, true);
      }
    } else {
      normalizeObjectSlots(children, slots);
    }
  } else if (children) {
    normalizeVNodeSlots(instance, children);
  }
};
const updateSlots = (instance, children, optimized) => {
  const { vnode, slots } = instance;
  let needDeletionCheck = true;
  let deletionComparisonTarget = EMPTY_OBJ;
  if (vnode.shapeFlag & 32) {
    const type = children._;
    if (type) {
      if (optimized && type === 1) {
        needDeletionCheck = false;
      } else {
        assignSlots(slots, children, optimized);
      }
    } else {
      needDeletionCheck = !children.$stable;
      normalizeObjectSlots(children, slots);
    }
    deletionComparisonTarget = children;
  } else if (children) {
    normalizeVNodeSlots(instance, children);
    deletionComparisonTarget = { default: 1 };
  }
  if (needDeletionCheck) {
    for (const key in slots) {
      if (!isInternalKey(key) && deletionComparisonTarget[key] == null) {
        delete slots[key];
      }
    }
  }
};

const queuePostRenderEffect = queueEffectWithSuspense ;
function createRenderer(options) {
  return baseCreateRenderer(options);
}
function baseCreateRenderer(options, createHydrationFns) {
  const target = getGlobalThis();
  target.__VUE__ = true;
  const {
    insert: hostInsert,
    remove: hostRemove,
    patchProp: hostPatchProp,
    createElement: hostCreateElement,
    createText: hostCreateText,
    createComment: hostCreateComment,
    setText: hostSetText,
    setElementText: hostSetElementText,
    parentNode: hostParentNode,
    nextSibling: hostNextSibling,
    setScopeId: hostSetScopeId = NOOP,
    insertStaticContent: hostInsertStaticContent
  } = options;
  const patch = (n1, n2, container, anchor = null, parentComponent = null, parentSuspense = null, namespace = void 0, slotScopeIds = null, optimized = !!n2.dynamicChildren) => {
    if (n1 === n2) {
      return;
    }
    if (n1 && !isSameVNodeType(n1, n2)) {
      anchor = getNextHostNode(n1);
      unmount(n1, parentComponent, parentSuspense, true);
      n1 = null;
    }
    if (n2.patchFlag === -2) {
      optimized = false;
      n2.dynamicChildren = null;
    }
    if (n2.dynamicChildren && n1 && n1.dynamicChildren && n1.dynamicChildren.hasOnce) {
      if (n2.dynamicChildren === EMPTY_ARR) {
        n2.dynamicChildren = [];
      }
      n2.dynamicChildren.hasOnce = true;
    }
    const { type, ref, shapeFlag } = n2;
    switch (type) {
      case Text:
        processText(n1, n2, container, anchor);
        break;
      case Comment:
        processCommentNode(n1, n2, container, anchor);
        break;
      case Static:
        if (n1 == null) {
          mountStaticNode(n2, container, anchor, namespace);
        }
        break;
      case Fragment:
        processFragment(
          n1,
          n2,
          container,
          anchor,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds,
          optimized
        );
        break;
      default:
        if (shapeFlag & 1) {
          processElement(
            n1,
            n2,
            container,
            anchor,
            parentComponent,
            parentSuspense,
            namespace,
            slotScopeIds,
            optimized
          );
        } else if (shapeFlag & 6) {
          processComponent(
            n1,
            n2,
            container,
            anchor,
            parentComponent,
            parentSuspense,
            namespace,
            slotScopeIds,
            optimized
          );
        } else if (shapeFlag & 64) {
          type.process(
            n1,
            n2,
            container,
            anchor,
            parentComponent,
            parentSuspense,
            namespace,
            slotScopeIds,
            optimized,
            internals
          );
        } else if (shapeFlag & 128) {
          type.process(
            n1,
            n2,
            container,
            anchor,
            parentComponent,
            parentSuspense,
            namespace,
            slotScopeIds,
            optimized,
            internals
          );
        } else ;
    }
    if (ref != null && parentComponent) {
      setRef(ref, n1 && n1.ref, parentSuspense, n2 || n1, !n2);
    } else if (ref == null && n1 && n1.ref != null) {
      setRef(n1.ref, null, parentSuspense, n1, true);
    }
  };
  const processText = (n1, n2, container, anchor) => {
    if (n1 == null) {
      hostInsert(
        n2.el = hostCreateText(n2.children),
        container,
        anchor
      );
    } else {
      const el = n2.el = n1.el;
      if (n2.children !== n1.children) {
        hostSetText(el, n2.children);
      }
    }
  };
  const processCommentNode = (n1, n2, container, anchor) => {
    if (n1 == null) {
      hostInsert(
        n2.el = hostCreateComment(n2.children || ""),
        container,
        anchor
      );
    } else {
      n2.el = n1.el;
    }
  };
  const mountStaticNode = (n2, container, anchor, namespace) => {
    [n2.el, n2.anchor] = hostInsertStaticContent(
      n2.children,
      container,
      anchor,
      namespace,
      n2.el,
      n2.anchor
    );
  };
  const moveStaticNode = ({ el, anchor }, container, nextSibling) => {
    let next;
    while (el && el !== anchor) {
      next = hostNextSibling(el);
      hostInsert(el, container, nextSibling);
      el = next;
    }
    hostInsert(anchor, container, nextSibling);
  };
  const removeStaticNode = ({ el, anchor }) => {
    let next;
    while (el && el !== anchor) {
      next = hostNextSibling(el);
      hostRemove(el);
      el = next;
    }
    hostRemove(anchor);
  };
  const processElement = (n1, n2, container, anchor, parentComponent, parentSuspense, namespace, slotScopeIds, optimized) => {
    if (n2.type === "svg") {
      namespace = "svg";
    } else if (n2.type === "math") {
      namespace = "mathml";
    }
    if (n1 == null) {
      mountElement(
        n2,
        container,
        anchor,
        parentComponent,
        parentSuspense,
        namespace,
        slotScopeIds,
        optimized
      );
    } else {
      const customElement = n1.el && n1.el._isVueCE ? n1.el : null;
      try {
        if (customElement) {
          customElement._beginPatch();
        }
        patchElement(
          n1,
          n2,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds,
          optimized
        );
      } finally {
        if (customElement) {
          customElement._endPatch();
        }
      }
    }
  };
  const mountElement = (vnode, container, anchor, parentComponent, parentSuspense, namespace, slotScopeIds, optimized) => {
    let el;
    let vnodeHook;
    const { props, shapeFlag, transition, dirs } = vnode;
    el = vnode.el = hostCreateElement(
      vnode.type,
      namespace,
      props && props.is,
      props
    );
    if (shapeFlag & 8) {
      hostSetElementText(el, vnode.children);
    } else if (shapeFlag & 16) {
      mountChildren(
        vnode.children,
        el,
        null,
        parentComponent,
        parentSuspense,
        resolveChildrenNamespace(vnode, namespace),
        slotScopeIds,
        optimized
      );
    }
    if (dirs) {
      invokeDirectiveHook(vnode, null, parentComponent, "created");
    }
    setScopeId(el, vnode, vnode.scopeId, slotScopeIds, parentComponent);
    if (props) {
      for (const key in props) {
        if (key !== "value" && !isReservedProp(key)) {
          hostPatchProp(el, key, null, props[key], namespace, parentComponent);
        }
      }
      if ("value" in props) {
        hostPatchProp(el, "value", null, props.value, namespace);
      }
      if (vnodeHook = props.onVnodeBeforeMount) {
        invokeVNodeHook(vnodeHook, parentComponent, vnode);
      }
    }
    if (dirs) {
      invokeDirectiveHook(vnode, null, parentComponent, "beforeMount");
    }
    const needCallTransitionHooks = needTransition(parentSuspense, transition);
    if (needCallTransitionHooks) {
      transition.beforeEnter(el);
    } else if (transition && !transition.persisted) {
      el[deferredEnterKey] = true;
    }
    hostInsert(el, container, anchor);
    if ((vnodeHook = props && props.onVnodeMounted) || needCallTransitionHooks || dirs) {
      queuePostRenderEffect(() => {
        try {
          vnodeHook && invokeVNodeHook(vnodeHook, parentComponent, vnode);
          needCallTransitionHooks && transition.enter(el);
          dirs && invokeDirectiveHook(vnode, null, parentComponent, "mounted");
        } finally {
        }
      }, parentSuspense);
    }
  };
  const setScopeId = (el, vnode, scopeId, slotScopeIds, parentComponent) => {
    if (scopeId) {
      hostSetScopeId(el, scopeId);
    }
    if (slotScopeIds) {
      for (let i = 0; i < slotScopeIds.length; i++) {
        hostSetScopeId(el, slotScopeIds[i]);
      }
    }
    if (parentComponent) {
      let subTree = parentComponent.subTree;
      if (vnode === subTree || isSuspense(subTree.type) && (subTree.ssContent === vnode || subTree.ssFallback === vnode)) {
        const parentVNode = parentComponent.vnode;
        setScopeId(
          el,
          parentVNode,
          parentVNode.scopeId,
          parentVNode.slotScopeIds,
          parentComponent.parent
        );
      }
    }
  };
  const mountChildren = (children, container, anchor, parentComponent, parentSuspense, namespace, slotScopeIds, optimized, start = 0) => {
    for (let i = start; i < children.length; i++) {
      const child = children[i] = optimized ? cloneIfMounted(children[i]) : normalizeVNode(children[i]);
      patch(
        null,
        child,
        container,
        anchor,
        parentComponent,
        parentSuspense,
        namespace,
        slotScopeIds,
        optimized
      );
    }
  };
  const patchElement = (n1, n2, parentComponent, parentSuspense, namespace, slotScopeIds, optimized) => {
    const el = n2.el = n1.el;
    let { patchFlag, dynamicChildren, dirs } = n2;
    patchFlag |= n1.patchFlag & 16;
    const oldProps = n1.props || EMPTY_OBJ;
    const newProps = n2.props || EMPTY_OBJ;
    let vnodeHook;
    parentComponent && toggleRecurse(parentComponent, false);
    if (vnodeHook = newProps.onVnodeBeforeUpdate) {
      invokeVNodeHook(vnodeHook, parentComponent, n2, n1);
    }
    if (dirs) {
      invokeDirectiveHook(n2, n1, parentComponent, "beforeUpdate");
    }
    parentComponent && toggleRecurse(parentComponent, true);
    if (
      // HMR updated, force full diff
      // #6385 the old vnode may be a user-wrapped non-isomorphic block
      // Force full diff when block metadata is unstable.
      dynamicChildren && (!n1.dynamicChildren || n1.dynamicChildren.length !== dynamicChildren.length)
    ) {
      patchFlag = 0;
      optimized = false;
      dynamicChildren = null;
    }
    if (oldProps.innerHTML && newProps.innerHTML == null || oldProps.textContent && newProps.textContent == null) {
      hostSetElementText(el, "");
    }
    if (dynamicChildren) {
      patchBlockChildren(
        n1.dynamicChildren,
        dynamicChildren,
        el,
        parentComponent,
        parentSuspense,
        resolveChildrenNamespace(n2, namespace),
        slotScopeIds
      );
    } else if (!optimized) {
      patchChildren(
        n1,
        n2,
        el,
        null,
        parentComponent,
        parentSuspense,
        resolveChildrenNamespace(n2, namespace),
        slotScopeIds,
        false
      );
    }
    if (patchFlag > 0) {
      if (patchFlag & 16) {
        patchProps(el, oldProps, newProps, parentComponent, namespace);
      } else {
        if (patchFlag & 2) {
          if (oldProps.class !== newProps.class) {
            hostPatchProp(el, "class", null, newProps.class, namespace);
          }
        }
        if (patchFlag & 4) {
          hostPatchProp(el, "style", oldProps.style, newProps.style, namespace);
        }
        if (patchFlag & 8) {
          const propsToUpdate = n2.dynamicProps;
          for (let i = 0; i < propsToUpdate.length; i++) {
            const key = propsToUpdate[i];
            const prev = oldProps[key];
            const next = newProps[key];
            if (next !== prev || key === "value") {
              hostPatchProp(el, key, prev, next, namespace, parentComponent);
            }
          }
        }
      }
      if (patchFlag & 1) {
        if (n1.children !== n2.children) {
          hostSetElementText(el, n2.children);
        }
      }
    } else if (!optimized && dynamicChildren == null) {
      patchProps(el, oldProps, newProps, parentComponent, namespace);
    }
    if ((vnodeHook = newProps.onVnodeUpdated) || dirs) {
      queuePostRenderEffect(() => {
        vnodeHook && invokeVNodeHook(vnodeHook, parentComponent, n2, n1);
        dirs && invokeDirectiveHook(n2, n1, parentComponent, "updated");
      }, parentSuspense);
    }
  };
  const patchBlockChildren = (oldChildren, newChildren, fallbackContainer, parentComponent, parentSuspense, namespace, slotScopeIds) => {
    for (let i = 0; i < newChildren.length; i++) {
      const oldVNode = oldChildren[i];
      const newVNode = newChildren[i];
      const oldEl = oldVNode.el || resolveAsyncComponentPlaceholder(oldVNode);
      const container = (
        // oldVNode may be an errored async setup() component inside Suspense
        // which will not have a mounted element
        oldEl && // - In the case of a Fragment, we need to provide the actual parent
        // of the Fragment itself so it can move its children.
        (oldVNode.type === Fragment || // - In the case of different nodes, there is going to be a replacement
        // which also requires the correct parent container
        !isSameVNodeType(oldVNode, newVNode) || // - In the case of a component, it could contain anything.
        oldVNode.shapeFlag & (6 | 64 | 128)) ? hostParentNode(oldEl) : (
          // In other cases, the parent container is not actually used so we
          // just pass the block element here to avoid a DOM parentNode call.
          fallbackContainer
        )
      );
      patch(
        oldVNode,
        newVNode,
        container,
        null,
        parentComponent,
        parentSuspense,
        namespace,
        slotScopeIds,
        true
      );
    }
  };
  const patchProps = (el, oldProps, newProps, parentComponent, namespace) => {
    if (oldProps !== newProps) {
      if (oldProps !== EMPTY_OBJ) {
        for (const key in oldProps) {
          if (!isReservedProp(key) && !(key in newProps)) {
            hostPatchProp(
              el,
              key,
              oldProps[key],
              null,
              namespace,
              parentComponent
            );
          }
        }
      }
      for (const key in newProps) {
        if (isReservedProp(key)) continue;
        const next = newProps[key];
        const prev = oldProps[key];
        if (next !== prev && key !== "value") {
          hostPatchProp(el, key, prev, next, namespace, parentComponent);
        }
      }
      if ("value" in newProps) {
        hostPatchProp(el, "value", oldProps.value, newProps.value, namespace);
      }
    }
  };
  const processFragment = (n1, n2, container, anchor, parentComponent, parentSuspense, namespace, slotScopeIds, optimized) => {
    const fragmentStartAnchor = n2.el = n1 ? n1.el : hostCreateText("");
    const fragmentEndAnchor = n2.anchor = n1 ? n1.anchor : hostCreateText("");
    let { patchFlag, dynamicChildren, slotScopeIds: fragmentSlotScopeIds } = n2;
    if (fragmentSlotScopeIds) {
      slotScopeIds = slotScopeIds ? slotScopeIds.concat(fragmentSlotScopeIds) : fragmentSlotScopeIds;
    }
    if (n1 == null) {
      hostInsert(fragmentStartAnchor, container, anchor);
      hostInsert(fragmentEndAnchor, container, anchor);
      mountChildren(
        // #10007
        // such fragment like `<></>` will be compiled into
        // a fragment which doesn't have a children.
        // In this case fallback to an empty array
        n2.children || [],
        container,
        fragmentEndAnchor,
        parentComponent,
        parentSuspense,
        namespace,
        slotScopeIds,
        optimized
      );
    } else {
      if (patchFlag > 0 && patchFlag & 64 && dynamicChildren && // #2715 the previous fragment could've been a BAILed one as a result
      // of renderSlot() with no valid children
      n1.dynamicChildren && n1.dynamicChildren.length === dynamicChildren.length) {
        patchBlockChildren(
          n1.dynamicChildren,
          dynamicChildren,
          container,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds
        );
        if (
          // #2080 if the stable fragment has a key, it's a <template v-for> that may
          //  get moved around. Make sure all root level vnodes inherit el.
          // #2134 or if it's a component root, it may also get moved around
          // as the component is being moved.
          n2.key != null || parentComponent && n2 === parentComponent.subTree
        ) {
          traverseStaticChildren(
            n1,
            n2,
            true
            /* shallow */
          );
        }
      } else {
        patchChildren(
          n1,
          n2,
          container,
          fragmentEndAnchor,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds,
          optimized
        );
      }
    }
  };
  const processComponent = (n1, n2, container, anchor, parentComponent, parentSuspense, namespace, slotScopeIds, optimized) => {
    n2.slotScopeIds = slotScopeIds;
    if (n1 == null) {
      if (n2.shapeFlag & 512) {
        parentComponent.ctx.activate(
          n2,
          container,
          anchor,
          namespace,
          optimized
        );
      } else {
        mountComponent(
          n2,
          container,
          anchor,
          parentComponent,
          parentSuspense,
          namespace,
          optimized
        );
      }
    } else {
      updateComponent(n1, n2, optimized);
    }
  };
  const mountComponent = (initialVNode, container, anchor, parentComponent, parentSuspense, namespace, optimized) => {
    const instance = (initialVNode.component = createComponentInstance(
      initialVNode,
      parentComponent,
      parentSuspense
    ));
    if (isKeepAlive(initialVNode)) {
      instance.ctx.renderer = internals;
    }
    {
      setupComponent(instance, false, optimized);
    }
    if (instance.asyncDep) {
      parentSuspense && parentSuspense.registerDep(
        instance,
        setupRenderEffect,
        optimized,
        namespace
      );
      if (!initialVNode.el) {
        const placeholder = instance.subTree = createVNode(Comment);
        processCommentNode(null, placeholder, container, anchor);
        initialVNode.placeholder = placeholder.el;
      }
    } else {
      setupRenderEffect(
        instance,
        initialVNode,
        container,
        anchor,
        parentSuspense,
        namespace,
        optimized
      );
    }
  };
  const updateComponent = (n1, n2, optimized) => {
    const instance = n2.component = n1.component;
    if (shouldUpdateComponent(n1, n2, optimized)) {
      if (instance.asyncDep && !instance.asyncResolved) {
        n2.el = n1.el;
        n2.placeholder = n1.placeholder;
        updateComponentPreRender(instance, n2, optimized);
        return;
      } else {
        instance.next = n2;
        instance.update();
      }
    } else {
      n2.el = n1.el;
      n2.placeholder = n1.placeholder;
      instance.vnode = n2;
    }
  };
  const setupRenderEffect = (instance, initialVNode, container, anchor, parentSuspense, namespace, optimized) => {
    const componentUpdateFn = () => {
      if (!instance.isMounted) {
        let vnodeHook;
        const { el, props } = initialVNode;
        const { bm, m, parent, root, type } = instance;
        const isAsyncWrapperVNode = isAsyncWrapper(initialVNode);
        toggleRecurse(instance, false);
        if (bm) {
          invokeArrayFns(bm);
        }
        if (!isAsyncWrapperVNode && (vnodeHook = props && props.onVnodeBeforeMount)) {
          invokeVNodeHook(vnodeHook, parent, initialVNode);
        }
        toggleRecurse(instance, true);
        {
          if (root.ce && root.ce._hasShadowRoot()) {
            root.ce._injectChildStyle(
              type,
              instance.parent ? instance.parent.type : void 0
            );
          }
          const subTree = instance.subTree = renderComponentRoot(instance);
          patch(
            null,
            subTree,
            container,
            anchor,
            instance,
            parentSuspense,
            namespace
          );
          initialVNode.el = subTree.el;
        }
        if (m) {
          queuePostRenderEffect(m, parentSuspense);
        }
        if (!isAsyncWrapperVNode && (vnodeHook = props && props.onVnodeMounted)) {
          const scopedInitialVNode = initialVNode;
          queuePostRenderEffect(
            () => invokeVNodeHook(vnodeHook, parent, scopedInitialVNode),
            parentSuspense
          );
        }
        if (initialVNode.shapeFlag & 256 || parent && isAsyncWrapper(parent.vnode) && parent.vnode.shapeFlag & 256) {
          instance.a && queuePostRenderEffect(instance.a, parentSuspense);
        }
        instance.isMounted = true;
        initialVNode = container = anchor = null;
      } else {
        let { next, bu, u, parent, vnode } = instance;
        {
          const unresolvedAsyncRoot = locateUnresolvedAsyncRoot(instance);
          if (unresolvedAsyncRoot) {
            if (next) {
              next.el = vnode.el;
              updateComponentPreRender(instance, next, optimized);
            }
            unresolvedAsyncRoot.asyncDep.then(() => {
              const retry = () => {
                if (instance.job.flags & 8) return;
                if (parentSuspense && parentSuspense.pendingBranch) {
                  queuePostRenderEffect(retry, parentSuspense);
                } else {
                  update();
                }
              };
              retry.flags = 16 | 32;
              queuePostRenderEffect(retry, parentSuspense);
            });
            return;
          }
        }
        let originNext = next;
        let vnodeHook;
        toggleRecurse(instance, false);
        if (next) {
          next.el = vnode.el;
          updateComponentPreRender(instance, next, optimized);
        } else {
          next = vnode;
        }
        if (bu) {
          invokeArrayFns(bu);
        }
        if (vnodeHook = next.props && next.props.onVnodeBeforeUpdate) {
          invokeVNodeHook(vnodeHook, parent, next, vnode);
        }
        toggleRecurse(instance, true);
        const nextTree = renderComponentRoot(instance);
        const prevTree = instance.subTree;
        instance.subTree = nextTree;
        patch(
          prevTree,
          nextTree,
          // parent may have changed if it's in a teleport. a root that is a
          // pending async component only has its placeholder comment
          hostParentNode(
            prevTree.el || resolveAsyncComponentPlaceholder(prevTree)
          ),
          // anchor may have changed if it's in a fragment
          getNextHostNode(prevTree),
          instance,
          parentSuspense,
          namespace
        );
        next.el = nextTree.el;
        if (originNext === null) {
          updateHOCHostEl(instance, nextTree.el);
        }
        if (u) {
          queuePostRenderEffect(u, parentSuspense);
        }
        if (vnodeHook = next.props && next.props.onVnodeUpdated) {
          queuePostRenderEffect(
            () => invokeVNodeHook(vnodeHook, parent, next, vnode),
            parentSuspense
          );
        }
      }
    };
    instance.scope.on();
    const effect = instance.effect = new ReactiveEffect(componentUpdateFn);
    instance.scope.off();
    const update = instance.update = effect.run.bind(effect);
    const job = instance.job = effect.runIfDirty.bind(effect);
    job.i = instance;
    job.id = instance.uid;
    effect.scheduler = () => queueJob(job);
    toggleRecurse(instance, true);
    update();
  };
  const updateComponentPreRender = (instance, nextVNode, optimized) => {
    nextVNode.component = instance;
    const prevProps = instance.vnode.props;
    instance.vnode = nextVNode;
    instance.next = null;
    updateProps(instance, nextVNode.props, prevProps, optimized);
    updateSlots(instance, nextVNode.children, optimized);
    pauseTracking();
    flushPreFlushCbs(instance);
    resetTracking();
  };
  const patchChildren = (n1, n2, container, anchor, parentComponent, parentSuspense, namespace, slotScopeIds, optimized = false) => {
    const c1 = n1 && n1.children;
    const prevShapeFlag = n1 ? n1.shapeFlag : 0;
    const c2 = n2.children;
    const { patchFlag, shapeFlag } = n2;
    if (patchFlag > 0) {
      if (patchFlag & 128) {
        patchKeyedChildren(
          c1,
          c2,
          container,
          anchor,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds,
          optimized
        );
        return;
      } else if (patchFlag & 256) {
        patchUnkeyedChildren(
          c1,
          c2,
          container,
          anchor,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds,
          optimized
        );
        return;
      }
    }
    if (shapeFlag & 8) {
      if (prevShapeFlag & 16) {
        unmountChildren(c1, parentComponent, parentSuspense);
      }
      if (c2 !== c1) {
        hostSetElementText(container, c2);
      }
    } else {
      if (prevShapeFlag & 16) {
        if (shapeFlag & 16) {
          patchKeyedChildren(
            c1,
            c2,
            container,
            anchor,
            parentComponent,
            parentSuspense,
            namespace,
            slotScopeIds,
            optimized
          );
        } else {
          unmountChildren(c1, parentComponent, parentSuspense, true);
        }
      } else {
        if (prevShapeFlag & 8) {
          hostSetElementText(container, "");
        }
        if (shapeFlag & 16) {
          mountChildren(
            c2,
            container,
            anchor,
            parentComponent,
            parentSuspense,
            namespace,
            slotScopeIds,
            optimized
          );
        }
      }
    }
  };
  const patchUnkeyedChildren = (c1, c2, container, anchor, parentComponent, parentSuspense, namespace, slotScopeIds, optimized) => {
    c1 = c1 || EMPTY_ARR;
    c2 = c2 || EMPTY_ARR;
    const oldLength = c1.length;
    const newLength = c2.length;
    const commonLength = Math.min(oldLength, newLength);
    let i;
    for (i = 0; i < commonLength; i++) {
      const nextChild = c2[i] = optimized ? cloneIfMounted(c2[i]) : normalizeVNode(c2[i]);
      patch(
        c1[i],
        nextChild,
        container,
        null,
        parentComponent,
        parentSuspense,
        namespace,
        slotScopeIds,
        optimized
      );
    }
    if (oldLength > newLength) {
      unmountChildren(
        c1,
        parentComponent,
        parentSuspense,
        true,
        false,
        commonLength
      );
    } else {
      mountChildren(
        c2,
        container,
        anchor,
        parentComponent,
        parentSuspense,
        namespace,
        slotScopeIds,
        optimized,
        commonLength
      );
    }
  };
  const patchKeyedChildren = (c1, c2, container, parentAnchor, parentComponent, parentSuspense, namespace, slotScopeIds, optimized) => {
    let i = 0;
    const l2 = c2.length;
    let e1 = c1.length - 1;
    let e2 = l2 - 1;
    while (i <= e1 && i <= e2) {
      const n1 = c1[i];
      const n2 = c2[i] = optimized ? cloneIfMounted(c2[i]) : normalizeVNode(c2[i]);
      if (isSameVNodeType(n1, n2)) {
        patch(
          n1,
          n2,
          container,
          null,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds,
          optimized
        );
      } else {
        break;
      }
      i++;
    }
    while (i <= e1 && i <= e2) {
      const n1 = c1[e1];
      const n2 = c2[e2] = optimized ? cloneIfMounted(c2[e2]) : normalizeVNode(c2[e2]);
      if (isSameVNodeType(n1, n2)) {
        patch(
          n1,
          n2,
          container,
          null,
          parentComponent,
          parentSuspense,
          namespace,
          slotScopeIds,
          optimized
        );
      } else {
        break;
      }
      e1--;
      e2--;
    }
    if (i > e1) {
      if (i <= e2) {
        const nextPos = e2 + 1;
        const anchor = nextPos < l2 ? c2[nextPos].el : parentAnchor;
        while (i <= e2) {
          patch(
            null,
            c2[i] = optimized ? cloneIfMounted(c2[i]) : normalizeVNode(c2[i]),
            container,
            anchor,
            parentComponent,
            parentSuspense,
            namespace,
            slotScopeIds,
            optimized
          );
          i++;
        }
      }
    } else if (i > e2) {
      while (i <= e1) {
        unmount(c1[i], parentComponent, parentSuspense, true);
        i++;
      }
    } else {
      const s1 = i;
      const s2 = i;
      const keyToNewIndexMap = /* @__PURE__ */ new Map();
      for (i = s2; i <= e2; i++) {
        const nextChild = c2[i] = optimized ? cloneIfMounted(c2[i]) : normalizeVNode(c2[i]);
        if (nextChild.key != null) {
          keyToNewIndexMap.set(nextChild.key, i);
        }
      }
      let j;
      let patched = 0;
      const toBePatched = e2 - s2 + 1;
      let moved = false;
      let maxNewIndexSoFar = 0;
      const newIndexToOldIndexMap = new Array(toBePatched);
      for (i = 0; i < toBePatched; i++) newIndexToOldIndexMap[i] = 0;
      for (i = s1; i <= e1; i++) {
        const prevChild = c1[i];
        if (patched >= toBePatched) {
          unmount(prevChild, parentComponent, parentSuspense, true);
          continue;
        }
        let newIndex;
        if (prevChild.key != null) {
          newIndex = keyToNewIndexMap.get(prevChild.key);
        } else {
          for (j = s2; j <= e2; j++) {
            if (newIndexToOldIndexMap[j - s2] === 0 && isSameVNodeType(prevChild, c2[j])) {
              newIndex = j;
              break;
            }
          }
        }
        if (newIndex === void 0) {
          unmount(prevChild, parentComponent, parentSuspense, true);
        } else {
          newIndexToOldIndexMap[newIndex - s2] = i + 1;
          if (newIndex >= maxNewIndexSoFar) {
            maxNewIndexSoFar = newIndex;
          } else {
            moved = true;
          }
          patch(
            prevChild,
            c2[newIndex],
            container,
            null,
            parentComponent,
            parentSuspense,
            namespace,
            slotScopeIds,
            optimized
          );
          patched++;
        }
      }
      const increasingNewIndexSequence = moved ? getSequence(newIndexToOldIndexMap) : EMPTY_ARR;
      j = increasingNewIndexSequence.length - 1;
      for (i = toBePatched - 1; i >= 0; i--) {
        const nextIndex = s2 + i;
        const nextChild = c2[nextIndex];
        const anchorVNode = c2[nextIndex + 1];
        const anchor = nextIndex + 1 < l2 ? (
          // #13559, #14173 fallback to el placeholder for unresolved async component
          anchorVNode.el || resolveAsyncComponentPlaceholder(anchorVNode)
        ) : parentAnchor;
        if (newIndexToOldIndexMap[i] === 0) {
          patch(
            null,
            nextChild,
            container,
            anchor,
            parentComponent,
            parentSuspense,
            namespace,
            slotScopeIds,
            optimized
          );
        } else if (moved) {
          if (j < 0 || i !== increasingNewIndexSequence[j]) {
            move(nextChild, container, anchor, 2);
          } else {
            j--;
          }
        }
      }
    }
  };
  const move = (vnode, container, anchor, moveType, parentSuspense = null) => {
    const { el, type, transition, children, shapeFlag } = vnode;
    if (shapeFlag & 6) {
      move(vnode.component.subTree, container, anchor, moveType);
      return;
    }
    if (shapeFlag & 128) {
      vnode.suspense.move(container, anchor, moveType);
      return;
    }
    if (shapeFlag & 64) {
      type.move(vnode, container, anchor, internals);
      return;
    }
    if (type === Fragment) {
      hostInsert(el, container, anchor);
      for (let i = 0; i < children.length; i++) {
        move(children[i], container, anchor, moveType);
      }
      hostInsert(vnode.anchor, container, anchor);
      return;
    }
    if (type === Static) {
      moveStaticNode(vnode, container, anchor);
      return;
    }
    const needTransition2 = moveType !== 2 && shapeFlag & 1 && transition;
    if (needTransition2) {
      if (moveType === 0) {
        if (transition.persisted && !el[leaveCbKey]) {
          hostInsert(el, container, anchor);
        } else {
          transition.beforeEnter(el);
          hostInsert(el, container, anchor);
          queuePostRenderEffect(() => transition.enter(el), parentSuspense);
        }
      } else {
        const { leave, delayLeave, afterLeave } = transition;
        const remove2 = () => {
          if (vnode.ctx.isUnmounted) {
            hostRemove(el);
          } else {
            hostInsert(el, container, anchor);
          }
        };
        const performLeave = () => {
          const wasLeaving = el._isLeaving || !!el[leaveCbKey];
          if (el._isLeaving) {
            el[leaveCbKey](
              true
              /* cancelled */
            );
          }
          if (transition.persisted && !wasLeaving) {
            remove2();
          } else {
            leave(el, () => {
              remove2();
              afterLeave && afterLeave();
            });
          }
        };
        if (delayLeave) {
          delayLeave(el, remove2, performLeave);
        } else {
          performLeave();
        }
      }
    } else {
      hostInsert(el, container, anchor);
    }
  };
  const unmount = (vnode, parentComponent, parentSuspense, doRemove = false, optimized = false) => {
    const {
      type,
      props,
      ref,
      children,
      dynamicChildren,
      shapeFlag,
      patchFlag,
      dirs,
      cacheIndex,
      memo
    } = vnode;
    if (patchFlag === -2 || dynamicChildren && dynamicChildren.hasOnce) {
      optimized = false;
    }
    if (ref != null) {
      pauseTracking();
      setRef(ref, null, parentSuspense, vnode, true);
      resetTracking();
    }
    if (cacheIndex != null && (!vnode.ctx || vnode.ctx === parentComponent)) {
      parentComponent.renderCache[cacheIndex] = void 0;
    }
    if (shapeFlag & 256 && parentComponent.ctx.deactivate(vnode)) {
      return;
    }
    const shouldInvokeDirs = shapeFlag & 1 && dirs;
    const shouldInvokeVnodeHook = !isAsyncWrapper(vnode);
    let vnodeHook;
    if (shouldInvokeVnodeHook && (vnodeHook = props && props.onVnodeBeforeUnmount)) {
      invokeVNodeHook(vnodeHook, parentComponent, vnode);
    }
    if (shapeFlag & 6) {
      unmountComponent(vnode.component, parentSuspense, doRemove);
    } else {
      if (shapeFlag & 128) {
        vnode.suspense.unmount(parentSuspense, doRemove);
        return;
      }
      if (shouldInvokeDirs) {
        invokeDirectiveHook(vnode, null, parentComponent, "beforeUnmount");
      }
      if (shapeFlag & 64) {
        vnode.type.remove(
          vnode,
          parentComponent,
          parentSuspense,
          internals,
          doRemove
        );
      } else if (dynamicChildren && // #5154
      // when v-once is used inside a block, setBlockTracking(-1) marks the
      // parent block with hasOnce: true
      // so that it doesn't take the fast path during unmount - otherwise
      // components nested in v-once are never unmounted.
      !dynamicChildren.hasOnce && // #1153: fast path should not be taken for non-stable (v-for) fragments
      (type !== Fragment || patchFlag > 0 && patchFlag & 64)) {
        unmountChildren(
          dynamicChildren,
          parentComponent,
          parentSuspense,
          false,
          true
        );
      } else if (type === Fragment && patchFlag & (128 | 256) || !optimized && shapeFlag & 16) {
        unmountChildren(children, parentComponent, parentSuspense);
      }
      if (doRemove) {
        remove(vnode);
      }
    }
    const shouldInvalidateMemo = memo != null && cacheIndex == null;
    if (shouldInvokeVnodeHook && (vnodeHook = props && props.onVnodeUnmounted) || shouldInvokeDirs || shouldInvalidateMemo) {
      queuePostRenderEffect(() => {
        vnodeHook && invokeVNodeHook(vnodeHook, parentComponent, vnode);
        shouldInvokeDirs && invokeDirectiveHook(vnode, null, parentComponent, "unmounted");
        if (shouldInvalidateMemo) {
          vnode.el = null;
        }
      }, parentSuspense);
    }
  };
  const remove = (vnode) => {
    const { type, el, anchor, transition } = vnode;
    const isFragment = type === Fragment;
    if (isFragment && !transition) {
      removeFragment(el, anchor);
      return;
    }
    if (type === Static) {
      removeStaticNode(vnode);
      if (transition && !transition.persisted && transition.afterLeave) {
        transition.afterLeave();
      }
      return;
    }
    const leavingNode = isFragment ? getTransitionRoot(vnode) : vnode;
    const performRemove = () => {
      if (isFragment) {
        if (hostParentNode(el)) {
          removeFragment(el, anchor);
        }
      } else {
        hostRemove(el);
      }
      if (transition && !transition.persisted && transition.afterLeave) {
        transition.afterLeave();
      }
    };
    if (leavingNode && leavingNode.shapeFlag & 1 && transition && !transition.persisted) {
      const { leave, delayLeave } = transition;
      const leavingEl = leavingNode.el;
      const performLeave = () => leave(leavingEl, performRemove);
      if (delayLeave) {
        delayLeave(leavingEl, performRemove, performLeave);
      } else {
        performLeave();
      }
    } else {
      performRemove();
    }
  };
  const removeFragment = (cur, end) => {
    let next;
    while (cur !== end) {
      next = hostNextSibling(cur);
      hostRemove(cur);
      cur = next;
    }
    hostRemove(end);
  };
  const unmountComponent = (instance, parentSuspense, doRemove) => {
    const { bum, scope, job, subTree, um, m, a } = instance;
    invalidateMount(m);
    invalidateMount(a);
    if (bum) {
      invokeArrayFns(bum);
    }
    scope.stop();
    if (job) {
      job.flags |= 8;
      unmount(subTree, instance, parentSuspense, doRemove);
    } else if (subTree) {
      subTree.transition = instance.vnode.transition;
      unmount(subTree, instance, parentSuspense, doRemove);
    }
    if (um) {
      queuePostRenderEffect(um, parentSuspense);
    }
    const markUnmounted = () => {
      instance.isUnmounted = true;
    };
    markUnmounted.flags = 16;
    queuePostRenderEffect(markUnmounted, parentSuspense);
  };
  const unmountChildren = (children, parentComponent, parentSuspense, doRemove = false, optimized = false, start = 0) => {
    for (let i = start; i < children.length; i++) {
      unmount(children[i], parentComponent, parentSuspense, doRemove, optimized);
    }
  };
  const getNextHostNode = (vnode) => {
    if (vnode.shapeFlag & 6) {
      return getNextHostNode(vnode.component.subTree);
    }
    if (vnode.shapeFlag & 128) {
      return vnode.suspense.next();
    }
    const el = hostNextSibling(vnode.anchor || vnode.el);
    const teleportEnd = el && el[TeleportEndKey];
    return teleportEnd ? hostNextSibling(teleportEnd) : el;
  };
  const render = (vnode, container, namespace) => {
    const minUid = vnode && container._vnode ? void 0 : vnode && vnode.component ? vnode.component.uid : getNextUid();
    flushOnAppMount(() => {
      if (vnode == null) {
        if (container._vnode) {
          unmount(container._vnode, null, null, true);
        }
      } else {
        patch(
          container._vnode || null,
          vnode,
          container,
          null,
          null,
          null,
          namespace
        );
      }
      container._vnode = vnode;
    }, minUid);
  };
  const internals = {
    p: patch,
    um: unmount,
    m: move,
    r: remove,
    mt: mountComponent,
    mc: mountChildren,
    pc: patchChildren,
    pbc: patchBlockChildren,
    n: getNextHostNode,
    o: options
  };
  let hydrate;
  return {
    render,
    hydrate,
    createApp: createAppAPI(render)
  };
}
function resolveChildrenNamespace({ type, props }, currentNamespace) {
  return currentNamespace === "svg" && type === "foreignObject" || currentNamespace === "mathml" && type === "annotation-xml" && props && props.encoding && props.encoding.includes("html") ? void 0 : currentNamespace;
}
function toggleRecurse({ effect, job }, allowed) {
  if (allowed) {
    effect.flags |= 32;
    job.flags |= 4;
  } else {
    effect.flags &= -33;
    job.flags &= -5;
  }
}
function needTransition(parentSuspense, transition) {
  return (!parentSuspense || parentSuspense && !parentSuspense.pendingBranch) && transition && !transition.persisted;
}
function traverseStaticChildren(n1, n2, shallow = false) {
  const ch1 = n1.children;
  const ch2 = n2.children;
  if (isArray$1(ch1) && isArray$1(ch2)) {
    for (let i = 0; i < ch1.length; i++) {
      const c1 = ch1[i];
      let c2 = ch2[i];
      if (c2.shapeFlag & 1 && !c2.dynamicChildren) {
        if (c2.patchFlag <= 0 || c2.patchFlag === 32) {
          c2 = ch2[i] = cloneIfMounted(ch2[i]);
          c2.el = c1.el;
        }
        if (!shallow && c2.patchFlag !== -2)
          traverseStaticChildren(c1, c2);
      }
      if (c2.type === Text) {
        if (c2.patchFlag === -1) {
          c2 = ch2[i] = cloneIfMounted(c2);
        }
        c2.el = c1.el;
      }
      if (c2.type === Comment && !c2.el) {
        c2.el = c1.el;
      }
    }
  }
}
function getSequence(arr) {
  const p = arr.slice();
  const result = [0];
  let i, j, u, v, c;
  const len = arr.length;
  for (i = 0; i < len; i++) {
    const arrI = arr[i];
    if (arrI !== 0) {
      j = result[result.length - 1];
      if (arr[j] < arrI) {
        p[i] = j;
        result.push(i);
        continue;
      }
      u = 0;
      v = result.length - 1;
      while (u < v) {
        c = u + v >> 1;
        if (arr[result[c]] < arrI) {
          u = c + 1;
        } else {
          v = c;
        }
      }
      if (arrI < arr[result[u]]) {
        if (u > 0) {
          p[i] = result[u - 1];
        }
        result[u] = i;
      }
    }
  }
  u = result.length;
  v = result[u - 1];
  while (u-- > 0) {
    result[u] = v;
    v = p[v];
  }
  return result;
}
function locateUnresolvedAsyncRoot(instance) {
  const subComponent = instance.subTree.component;
  if (subComponent) {
    if (subComponent.asyncDep && !subComponent.asyncResolved) {
      return subComponent;
    } else {
      return locateUnresolvedAsyncRoot(subComponent);
    }
  }
}
function invalidateMount(hooks) {
  if (hooks) {
    for (let i = 0; i < hooks.length; i++)
      hooks[i].flags |= 8;
  }
}
function resolveAsyncComponentPlaceholder(anchorVnode) {
  if (anchorVnode.placeholder) {
    return anchorVnode.placeholder;
  }
  const instance = anchorVnode.component;
  if (instance) {
    return resolveAsyncComponentPlaceholder(instance.subTree);
  }
  const suspense = anchorVnode.suspense;
  if (suspense && suspense.activeBranch) {
    return resolveAsyncComponentPlaceholder(suspense.activeBranch);
  }
  return null;
}

const isSuspense = (type) => type.__isSuspense;
const deferredEnterKey = /* @__PURE__ */ Symbol("_deferredEnter");
function queueEffectWithSuspense(fn, suspense) {
  if (suspense && suspense.pendingBranch) {
    if (isArray$1(fn)) {
      suspense.effects.push(...fn);
    } else {
      suspense.effects.push(fn);
    }
  } else {
    queuePostFlushCb(fn);
  }
}

const Fragment = /* @__PURE__ */ Symbol.for("v-fgt");
const Text = /* @__PURE__ */ Symbol.for("v-txt");
const Comment = /* @__PURE__ */ Symbol.for("v-cmt");
const Static = /* @__PURE__ */ Symbol.for("v-stc");
const blockStack = [];
let currentBlock = null;
function openBlock(disableTracking = false) {
  blockStack.push(currentBlock = disableTracking ? null : []);
}
function closeBlock() {
  blockStack.pop();
  currentBlock = blockStack[blockStack.length - 1] || null;
}
let isBlockTreeEnabled = 1;
function setBlockTracking(value, inVOnce = false) {
  isBlockTreeEnabled += value;
  if (value < 0 && currentBlock && inVOnce) {
    currentBlock.hasOnce = true;
  }
}
function setupBlock(vnode) {
  vnode.dynamicChildren = isBlockTreeEnabled > 0 ? currentBlock || EMPTY_ARR : null;
  closeBlock();
  if (isBlockTreeEnabled > 0 && currentBlock) {
    currentBlock.push(vnode);
  }
  return vnode;
}
function createElementBlock(type, props, children, patchFlag, dynamicProps, shapeFlag) {
  return setupBlock(
    createBaseVNode(
      type,
      props,
      children,
      patchFlag,
      dynamicProps,
      shapeFlag,
      true
    )
  );
}
function createBlock(type, props, children, patchFlag, dynamicProps) {
  return setupBlock(
    createVNode(
      type,
      props,
      children,
      patchFlag,
      dynamicProps,
      true
    )
  );
}
function isVNode(value) {
  return value ? value.__v_isVNode === true : false;
}
function isSameVNodeType(n1, n2) {
  return n1.type === n2.type && n1.key === n2.key;
}
const normalizeKey = ({ key }) => key != null ? key : null;
const normalizeRef = ({
  ref,
  ref_key,
  ref_for
}) => {
  if (typeof ref === "number") {
    ref = "" + ref;
  }
  return ref != null ? isString(ref) || isRef(ref) || isFunction(ref) ? { i: currentRenderingInstance, r: ref, k: ref_key, f: !!ref_for } : ref : null;
};
function createBaseVNode(type, props = null, children = null, patchFlag = 0, dynamicProps = null, shapeFlag = type === Fragment ? 0 : 1, isBlockNode = false, needFullChildrenNormalization = false) {
  const vnode = {
    __v_isVNode: true,
    __v_skip: true,
    type,
    props,
    key: props && normalizeKey(props),
    ref: props && normalizeRef(props),
    scopeId: currentScopeId,
    slotScopeIds: null,
    children,
    component: null,
    suspense: null,
    ssContent: null,
    ssFallback: null,
    dirs: null,
    transition: null,
    el: null,
    anchor: null,
    target: null,
    targetStart: null,
    targetAnchor: null,
    staticCount: 0,
    shapeFlag,
    patchFlag,
    dynamicProps,
    dynamicChildren: null,
    appContext: null,
    ctx: currentRenderingInstance
  };
  if (needFullChildrenNormalization) {
    normalizeChildren(vnode, children);
    if (shapeFlag & 128) {
      type.normalize(vnode);
    }
  } else if (children) {
    vnode.shapeFlag |= isString(children) ? 8 : 16;
  }
  if (isBlockTreeEnabled > 0 && // avoid a block node from tracking itself
  !isBlockNode && // has current parent block
  currentBlock && // presence of a patch flag indicates this node needs patching on updates.
  // component nodes also should always be patched, because even if the
  // component doesn't need to update, it needs to persist the instance on to
  // the next vnode so that it can be properly unmounted later.
  (vnode.patchFlag > 0 || shapeFlag & 6) && // the EVENTS flag is only for hydration and if it is the only flag, the
  // vnode should not be considered dynamic due to handler caching.
  vnode.patchFlag !== 32) {
    currentBlock.push(vnode);
  }
  return vnode;
}
const createVNode = _createVNode;
function _createVNode(type, props = null, children = null, patchFlag = 0, dynamicProps = null, isBlockNode = false) {
  if (!type || type === NULL_DYNAMIC_COMPONENT) {
    type = Comment;
  }
  if (isVNode(type)) {
    const cloned = cloneVNode(
      type,
      props,
      true
      /* mergeRef: true */
    );
    if (children) {
      normalizeChildren(cloned, children);
    }
    if (isBlockTreeEnabled > 0 && !isBlockNode && currentBlock) {
      if (cloned.shapeFlag & 6) {
        currentBlock[currentBlock.indexOf(type)] = cloned;
      } else {
        currentBlock.push(cloned);
      }
    }
    cloned.patchFlag = -2;
    return cloned;
  }
  if (isClassComponent(type)) {
    type = type.__vccOpts;
  }
  if (props) {
    props = guardReactiveProps(props);
    let { class: klass, style } = props;
    if (klass && !isString(klass)) {
      props.class = normalizeClass(klass);
    }
    if (isObject(style)) {
      if (isProxy(style) && !isArray$1(style)) {
        style = extend({}, style);
      }
      props.style = normalizeStyle(style);
    }
  }
  const shapeFlag = isString(type) ? 1 : isSuspense(type) ? 128 : isTeleport(type) ? 64 : isObject(type) ? 4 : isFunction(type) ? 2 : 0;
  return createBaseVNode(
    type,
    props,
    children,
    patchFlag,
    dynamicProps,
    shapeFlag,
    isBlockNode,
    true
  );
}
function guardReactiveProps(props) {
  if (!props) return null;
  if (isProxy(props)) return extend({}, props);
  return isInternalObject(props) ? extend({}, props[rawAttrsKey] || props) : props;
}
function cloneVNode(vnode, extraProps, mergeRef = false, cloneTransition = false) {
  const { props, ref, patchFlag, children, transition } = vnode;
  const mergedProps = extraProps ? mergeProps(props || {}, extraProps) : props;
  const cloned = {
    __v_isVNode: true,
    __v_skip: true,
    type: vnode.type,
    props: mergedProps,
    key: mergedProps && normalizeKey(mergedProps),
    ref: extraProps && extraProps.ref ? (
      // #2078 in the case of <component :is="vnode" ref="extra"/>
      // if the vnode itself already has a ref, cloneVNode will need to merge
      // the refs so the single vnode can be set on multiple refs
      mergeRef && ref ? isArray$1(ref) ? ref.concat(normalizeRef(extraProps)) : [ref, normalizeRef(extraProps)] : normalizeRef(extraProps)
    ) : ref,
    scopeId: vnode.scopeId,
    slotScopeIds: vnode.slotScopeIds,
    children: children,
    target: vnode.target,
    targetStart: vnode.targetStart,
    targetAnchor: vnode.targetAnchor,
    staticCount: vnode.staticCount,
    shapeFlag: vnode.shapeFlag,
    // if the vnode is cloned with extra props, we can no longer assume its
    // existing patch flag to be reliable and need to add the FULL_PROPS flag.
    // note: preserve flag for fragments since they use the flag for children
    // fast paths only.
    patchFlag: extraProps && vnode.type !== Fragment ? patchFlag === -1 ? 16 : patchFlag | 16 : patchFlag,
    dynamicProps: vnode.dynamicProps,
    dynamicChildren: vnode.dynamicChildren,
    appContext: vnode.appContext,
    dirs: vnode.dirs,
    transition,
    // These should technically only be non-null on mounted VNodes. However,
    // they *should* be copied for kept-alive vnodes. So we just always copy
    // them since them being non-null during a mount doesn't affect the logic as
    // they will simply be overwritten.
    component: vnode.component,
    suspense: vnode.suspense,
    ssContent: vnode.ssContent && cloneVNode(vnode.ssContent),
    ssFallback: vnode.ssFallback && cloneVNode(vnode.ssFallback),
    placeholder: vnode.placeholder,
    el: vnode.el,
    anchor: vnode.anchor,
    ctx: vnode.ctx,
    ce: vnode.ce,
    cacheIndex: vnode.cacheIndex
  };
  if (transition && cloneTransition) {
    setTransitionHooks(
      cloned,
      transition.clone(cloned)
    );
  }
  return cloned;
}
function createTextVNode(text = " ", flag = 0) {
  return createVNode(Text, null, text, flag);
}
function createStaticVNode(content, numberOfNodes) {
  const vnode = createVNode(Static, null, content);
  vnode.staticCount = numberOfNodes;
  return vnode;
}
function createCommentVNode(text = "", asBlock = false) {
  return asBlock ? (openBlock(), createBlock(Comment, null, text)) : createVNode(Comment, null, text);
}
function normalizeVNode(child) {
  if (child == null || typeof child === "boolean") {
    return createVNode(Comment);
  } else if (isArray$1(child)) {
    return createVNode(
      Fragment,
      null,
      // #3666, avoid reference pollution when reusing vnode
      child.slice()
    );
  } else if (isVNode(child)) {
    return cloneIfMounted(child);
  } else {
    return createVNode(Text, null, String(child));
  }
}
function cloneIfMounted(child) {
  return child.el === null && child.patchFlag !== -1 || child.memo ? child : cloneVNode(child);
}
function normalizeChildren(vnode, children) {
  let type = 0;
  const { shapeFlag } = vnode;
  if (children == null) {
    children = null;
  } else if (isArray$1(children)) {
    type = 16;
  } else if (typeof children === "object") {
    if (shapeFlag & (1 | 64)) {
      const slot = children.default;
      if (slot) {
        slot._c && (slot._d = false);
        normalizeChildren(vnode, slot());
        slot._c && (slot._d = true);
      }
      return;
    } else {
      type = 32;
      const slotFlag = children._;
      if (!slotFlag && !isInternalObject(children)) {
        children._ctx = currentRenderingInstance;
      } else if (slotFlag === 3 && currentRenderingInstance) {
        if (currentRenderingInstance.slots._ === 1) {
          children._ = 1;
        } else {
          children._ = 2;
          vnode.patchFlag |= 1024;
        }
      }
    }
  } else if (isFunction(children)) {
    if (shapeFlag & (1 | 64)) {
      normalizeChildren(vnode, { default: children });
      return;
    }
    children = { default: children, _ctx: currentRenderingInstance };
    type = 32;
  } else {
    children = String(children);
    if (shapeFlag & 64) {
      type = 16;
      children = [createTextVNode(children)];
    } else {
      type = 8;
    }
  }
  vnode.children = children;
  vnode.shapeFlag |= type;
}
function mergeProps(...args) {
  const ret = {};
  for (let i = 0; i < args.length; i++) {
    const toMerge = args[i];
    for (const key in toMerge) {
      if (key === "class") {
        if (ret.class !== toMerge.class) {
          ret.class = normalizeClass([ret.class, toMerge.class]);
        }
      } else if (key === "style") {
        ret.style = normalizeStyle([ret.style, toMerge.style]);
      } else if (isOn(key)) {
        const existing = ret[key];
        const incoming = toMerge[key];
        if (incoming && existing !== incoming && !(isArray$1(existing) && existing.includes(incoming))) {
          ret[key] = existing ? [].concat(existing, incoming) : incoming;
        } else if (incoming == null && existing == null && // mergeProps({ 'onUpdate:modelValue': undefined }) should not retain
        // the model listener.
        !isModelListener(key)) {
          ret[key] = incoming;
        }
      } else if (key !== "") {
        ret[key] = toMerge[key];
      }
    }
  }
  return ret;
}
function invokeVNodeHook(hook, instance, vnode, prevVNode = null) {
  callWithAsyncErrorHandling(hook, instance, 7, [
    vnode,
    prevVNode
  ]);
}

const emptyAppContext = /* @__PURE__ */ createAppContext();
let uid = 0;
function getNextUid() {
  return uid;
}
function createComponentInstance(vnode, parent, suspense) {
  const type = vnode.type;
  const appContext = (parent ? parent.appContext : vnode.appContext) || emptyAppContext;
  const instance = {
    uid: uid++,
    vnode,
    type,
    parent,
    appContext,
    root: null,
    // to be immediately set
    next: null,
    subTree: null,
    // will be set synchronously right after creation
    effect: null,
    update: null,
    // will be set synchronously right after creation
    job: null,
    scope: new EffectScope(
      true
      /* detached */
    ),
    render: null,
    proxy: null,
    exposed: null,
    exposeProxy: null,
    withProxy: null,
    provides: parent ? parent.provides : Object.create(appContext.provides),
    ids: parent ? parent.ids : ["", 0, 0],
    accessCache: null,
    renderCache: [],
    // local resolved assets
    components: null,
    directives: null,
    // resolved props and emits options
    propsOptions: normalizePropsOptions(type, appContext),
    emitsOptions: normalizeEmitsOptions(type, appContext),
    // emit
    emit: null,
    // to be set immediately
    emitted: null,
    // props default value
    propsDefaults: EMPTY_OBJ,
    // inheritAttrs
    inheritAttrs: type.inheritAttrs,
    // state
    ctx: EMPTY_OBJ,
    data: EMPTY_OBJ,
    props: EMPTY_OBJ,
    attrs: EMPTY_OBJ,
    slots: EMPTY_OBJ,
    refs: EMPTY_OBJ,
    setupState: EMPTY_OBJ,
    setupContext: null,
    // suspense related
    suspense,
    suspenseId: suspense ? suspense.pendingId : 0,
    asyncDep: null,
    asyncResolved: false,
    // lifecycle hooks
    // not using enums here because it results in computed properties
    isMounted: false,
    isUnmounted: false,
    isDeactivated: false,
    bc: null,
    c: null,
    bm: null,
    m: null,
    bu: null,
    u: null,
    um: null,
    bum: null,
    da: null,
    a: null,
    rtg: null,
    rtc: null,
    ec: null,
    sp: null
  };
  {
    instance.ctx = { _: instance };
  }
  instance.root = parent ? parent.root : instance;
  instance.emit = emit.bind(null, instance);
  if (vnode.ce) {
    vnode.ce(instance);
  }
  return instance;
}
let currentInstance = null;
const getCurrentInstance = () => currentInstance || currentRenderingInstance;
let internalSetCurrentInstance;
let setInSSRSetupState;
{
  const g = getGlobalThis();
  const registerGlobalSetter = (key, setter) => {
    let setters;
    if (!(setters = g[key])) setters = g[key] = [];
    setters.push(setter);
    return (v) => {
      if (setters.length > 1) setters.forEach((set) => set(v));
      else setters[0](v);
    };
  };
  internalSetCurrentInstance = registerGlobalSetter(
    `__VUE_INSTANCE_SETTERS__`,
    (v) => currentInstance = v
  );
  setInSSRSetupState = registerGlobalSetter(
    `__VUE_SSR_SETTERS__`,
    (v) => isInSSRComponentSetup = v
  );
}
const setCurrentInstance = (instance) => {
  const prev = currentInstance;
  internalSetCurrentInstance(instance);
  instance.scope.on();
  return () => {
    instance.scope.off();
    internalSetCurrentInstance(prev);
  };
};
const unsetCurrentInstance = () => {
  currentInstance && currentInstance.scope.off();
  internalSetCurrentInstance(null);
};
function isStatefulComponent(instance) {
  return instance.vnode.shapeFlag & 4;
}
let isInSSRComponentSetup = false;
function setupComponent(instance, isSSR = false, optimized = false) {
  isSSR && setInSSRSetupState(isSSR);
  const { props, children } = instance.vnode;
  const isStateful = isStatefulComponent(instance);
  initProps(instance, props, isStateful, isSSR);
  initSlots(instance, children, optimized || isSSR);
  const setupResult = isStateful ? setupStatefulComponent(instance, isSSR) : void 0;
  isSSR && setInSSRSetupState(false);
  return setupResult;
}
function setupStatefulComponent(instance, isSSR) {
  const Component = instance.type;
  instance.accessCache = /* @__PURE__ */ Object.create(null);
  instance.proxy = new Proxy(instance.ctx, PublicInstanceProxyHandlers);
  const { setup } = Component;
  if (setup) {
    pauseTracking();
    const setupContext = instance.setupContext = setup.length > 1 ? createSetupContext(instance) : null;
    const reset = setCurrentInstance(instance);
    const setupResult = callWithErrorHandling(
      setup,
      instance,
      0,
      [
        instance.props,
        setupContext
      ]
    );
    const isAsyncSetup = isPromise(setupResult);
    resetTracking();
    reset();
    if ((isAsyncSetup || instance.sp) && !isAsyncWrapper(instance)) {
      markAsyncBoundary(instance);
    }
    if (isAsyncSetup) {
      setupResult.then(unsetCurrentInstance, unsetCurrentInstance);
      if (isSSR) {
        return setupResult.then((resolvedResult) => {
          setInSSRSetupState(true);
          try {
            handleSetupResult(instance, resolvedResult, isSSR);
          } finally {
            setInSSRSetupState(false);
          }
        }).catch((e) => {
          handleError(e, instance, 0, void 0, true);
          instance.ssrRender = (_, push) => push("<!---->");
        });
      } else {
        instance.asyncDep = setupResult;
      }
    } else {
      handleSetupResult(instance, setupResult);
    }
  } else {
    finishComponentSetup(instance);
  }
}
function handleSetupResult(instance, setupResult, isSSR) {
  if (isFunction(setupResult)) {
    if (instance.type.__ssrInlineRender) {
      instance.ssrRender = setupResult;
    } else {
      instance.render = setupResult;
    }
  } else if (isObject(setupResult)) {
    instance.setupState = proxyRefs(setupResult);
  } else ;
  finishComponentSetup(instance);
}
function finishComponentSetup(instance, isSSR, skipOptions) {
  const Component = instance.type;
  if (!instance.render) {
    instance.render = Component.render || NOOP;
  }
  {
    const reset = setCurrentInstance(instance);
    pauseTracking();
    try {
      applyOptions(instance);
    } finally {
      resetTracking();
      reset();
    }
  }
}
const rawAttrsKey = /* @__PURE__ */ Symbol();
const attrsProxyHandlers = {
  get(target, key) {
    track(target, "get", "");
    return key === rawAttrsKey ? target : target[key];
  }
};
function createSetupContext(instance) {
  const expose = (exposed) => {
    instance.exposed = exposed || {};
  };
  {
    return {
      attrs: new Proxy(instance.attrs, attrsProxyHandlers),
      slots: instance.slots,
      emit: instance.emit,
      expose
    };
  }
}
function getComponentPublicInstance(instance) {
  if (instance.exposed) {
    return instance.exposeProxy || (instance.exposeProxy = new Proxy(proxyRefs(markRaw(instance.exposed)), {
      get(target, key) {
        if (key in target) {
          return target[key];
        } else if (key in publicPropertiesMap) {
          return publicPropertiesMap[key](instance);
        }
      },
      has(target, key) {
        return key in target || key in publicPropertiesMap;
      }
    }));
  } else {
    return instance.proxy;
  }
}
const classifyRE = /(?:^|[-_])\w/g;
const classify = (str) => str.replace(classifyRE, (c) => c.toUpperCase()).replace(/[-_]/g, "");
function getComponentName(Component, includeInferred = true) {
  return isFunction(Component) ? Component.displayName || Component.name : Component.name || includeInferred && Component.__name;
}
function formatComponentName(instance, Component, isRoot = false) {
  let name = getComponentName(Component);
  if (!name && Component.__file) {
    const match = Component.__file.match(/([^/\\]+)\.\w+$/);
    if (match) {
      name = match[1];
    }
  }
  if (!name && instance) {
    const inferFromRegistry = (registry) => {
      for (const key in registry) {
        if (registry[key] === Component) {
          return key;
        }
      }
    };
    name = inferFromRegistry(instance.components) || instance.parent && inferFromRegistry(
      instance.parent.type.components
    ) || inferFromRegistry(instance.appContext.components);
  }
  return name ? classify(name) : isRoot ? `App` : `Anonymous`;
}
function isClassComponent(value) {
  return isFunction(value) && "__vccOpts" in value;
}

const computed = (getterOrOptions, debugOptions) => {
  const c = computed$1(getterOrOptions, debugOptions, isInSSRComponentSetup);
  return c;
};

function h(type, propsOrChildren, children) {
  try {
    setBlockTracking(-1);
    const l = arguments.length;
    if (l === 2) {
      if (isObject(propsOrChildren) && !isArray$1(propsOrChildren)) {
        if (isVNode(propsOrChildren)) {
          return createVNode(type, null, [propsOrChildren]);
        }
        return createVNode(type, propsOrChildren);
      } else {
        return createVNode(type, null, propsOrChildren);
      }
    } else {
      if (l > 3) {
        children = Array.prototype.slice.call(arguments, 2);
      } else if (l === 3 && isVNode(children)) {
        children = [children];
      }
      return createVNode(type, propsOrChildren, children);
    }
  } finally {
    setBlockTracking(1);
  }
}

const version = "3.5.47";

/**
* @vue/runtime-dom v3.5.47
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/

let policy = void 0;
const tt = typeof window !== "undefined" && window.trustedTypes;
if (tt) {
  try {
    policy = /* @__PURE__ */ tt.createPolicy("vue", {
      createHTML: (val) => val
    });
  } catch (e) {
  }
}
const unsafeToTrustedHTML = policy ? (val) => policy.createHTML(val) : (val) => val;
const svgNS = "http://www.w3.org/2000/svg";
const mathmlNS = "http://www.w3.org/1998/Math/MathML";
const doc = typeof document !== "undefined" ? document : null;
const templateContainer = doc && /* @__PURE__ */ doc.createElement("template");
const nodeOps = {
  insert: (child, parent, anchor) => {
    parent.insertBefore(child, anchor || null);
  },
  remove: (child) => {
    const parent = child.parentNode;
    if (parent) {
      parent.removeChild(child);
    }
  },
  createElement: (tag, namespace, is, props) => {
    const el = namespace === "svg" ? doc.createElementNS(svgNS, tag) : namespace === "mathml" ? doc.createElementNS(mathmlNS, tag) : is ? doc.createElement(tag, { is }) : doc.createElement(tag);
    if (tag === "select" && props && props.multiple != null) {
      el.setAttribute("multiple", props.multiple);
    }
    return el;
  },
  createText: (text) => doc.createTextNode(text),
  createComment: (text) => doc.createComment(text),
  setText: (node, text) => {
    node.nodeValue = text;
  },
  setElementText: (el, text) => {
    el.textContent = text;
  },
  parentNode: (node) => node.parentNode,
  nextSibling: (node) => node.nextSibling,
  querySelector: (selector) => doc.querySelector(selector),
  setScopeId(el, id) {
    el.setAttribute(id, "");
  },
  // __UNSAFE__
  // Reason: innerHTML.
  // Static content here can only come from compiled templates.
  // As long as the user only uses trusted templates, this is safe.
  insertStaticContent(content, parent, anchor, namespace, start, end) {
    const before = anchor ? anchor.previousSibling : parent.lastChild;
    if (start && (start === end || start.nextSibling)) {
      while (true) {
        parent.insertBefore(start.cloneNode(true), anchor);
        if (start === end || !(start = start.nextSibling)) break;
      }
    } else {
      templateContainer.innerHTML = unsafeToTrustedHTML(
        namespace === "svg" ? `<svg>${content}</svg>` : namespace === "mathml" ? `<math>${content}</math>` : content
      );
      const template = templateContainer.content;
      if (namespace === "svg" || namespace === "mathml") {
        const wrapper = template.firstChild;
        while (wrapper.firstChild) {
          template.appendChild(wrapper.firstChild);
        }
        template.removeChild(wrapper);
      }
      parent.insertBefore(template, anchor);
    }
    return [
      // first
      before ? before.nextSibling : parent.firstChild,
      // last
      anchor ? anchor.previousSibling : parent.lastChild
    ];
  }
};

const TRANSITION = "transition";
const ANIMATION = "animation";
const vtcKey = /* @__PURE__ */ Symbol("_vtc");
const DOMTransitionPropsValidators = {
  name: String,
  type: String,
  css: {
    type: Boolean,
    default: true
  },
  duration: [String, Number, Object],
  enterFromClass: String,
  enterActiveClass: String,
  enterToClass: String,
  appearFromClass: String,
  appearActiveClass: String,
  appearToClass: String,
  leaveFromClass: String,
  leaveActiveClass: String,
  leaveToClass: String
};
const TransitionPropsValidators = /* @__PURE__ */ extend(
  {},
  BaseTransitionPropsValidators,
  DOMTransitionPropsValidators
);
const decorate$1 = (t) => {
  t.displayName = "Transition";
  t.props = TransitionPropsValidators;
  return t;
};
const Transition = /* @__PURE__ */ decorate$1(
  (props, { slots }) => h(BaseTransition, resolveTransitionProps(props), slots)
);
const callHook = (hook, args = []) => {
  if (isArray$1(hook)) {
    hook.forEach((h2) => h2(...args));
  } else if (hook) {
    hook(...args);
  }
};
const hasExplicitCallback = (hook) => {
  return hook ? isArray$1(hook) ? hook.some((h2) => h2.length > 1) : hook.length > 1 : false;
};
function resolveTransitionProps(rawProps) {
  const baseProps = {};
  for (const key in rawProps) {
    if (!(key in DOMTransitionPropsValidators)) {
      baseProps[key] = rawProps[key];
    }
  }
  if (rawProps.css === false) {
    return baseProps;
  }
  const {
    name = "v",
    type,
    duration,
    enterFromClass = `${name}-enter-from`,
    enterActiveClass = `${name}-enter-active`,
    enterToClass = `${name}-enter-to`,
    appearFromClass = enterFromClass,
    appearActiveClass = enterActiveClass,
    appearToClass = enterToClass,
    leaveFromClass = `${name}-leave-from`,
    leaveActiveClass = `${name}-leave-active`,
    leaveToClass = `${name}-leave-to`
  } = rawProps;
  const durations = normalizeDuration(duration);
  const enterDuration = durations && durations[0];
  const leaveDuration = durations && durations[1];
  const {
    onBeforeEnter,
    onEnter,
    onEnterCancelled,
    onLeave,
    onLeaveCancelled,
    onBeforeAppear = onBeforeEnter,
    onAppear = onEnter,
    onAppearCancelled = onEnterCancelled
  } = baseProps;
  const finishEnter = (el, isAppear, done, isCancelled) => {
    el._enterResolve = void 0;
    el._enterCancelled = isCancelled;
    removeTransitionClass(el, isAppear ? appearToClass : enterToClass);
    removeTransitionClass(el, isAppear ? appearActiveClass : enterActiveClass);
    done && done();
  };
  const finishLeave = (el, done) => {
    el._leaveResolve = void 0;
    el._isLeaving = false;
    removeTransitionClass(el, leaveFromClass);
    removeTransitionClass(el, leaveToClass);
    removeTransitionClass(el, leaveActiveClass);
    done && done();
  };
  const makeEnterHook = (isAppear) => {
    return (el, done) => {
      const hook = isAppear ? onAppear : onEnter;
      const resolve = () => {
        if (el._enterResolve === resolve) {
          finishEnter(el, isAppear, done);
        }
      };
      el._enterResolve = resolve;
      callHook(hook, [el, resolve]);
      nextFrame(() => {
        removeTransitionClass(el, isAppear ? appearFromClass : enterFromClass);
        if (el._enterResolve !== resolve) {
          return;
        }
        addTransitionClass(el, isAppear ? appearToClass : enterToClass);
        if (!hasExplicitCallback(hook)) {
          whenTransitionEnds(el, type, enterDuration, resolve);
        }
      });
    };
  };
  return extend(baseProps, {
    onBeforeEnter(el) {
      callHook(onBeforeEnter, [el]);
      addTransitionClass(el, enterFromClass);
      addTransitionClass(el, enterActiveClass);
    },
    onBeforeAppear(el) {
      callHook(onBeforeAppear, [el]);
      addTransitionClass(el, appearFromClass);
      addTransitionClass(el, appearActiveClass);
    },
    onEnter: makeEnterHook(false),
    onAppear: makeEnterHook(true),
    onLeave(el, done) {
      el._isLeaving = true;
      const resolve = () => {
        if (el._leaveResolve === resolve) {
          finishLeave(el, done);
        }
      };
      el._leaveResolve = resolve;
      addTransitionClass(el, leaveFromClass);
      if (!el._enterCancelled) {
        forceReflow(el);
        addTransitionClass(el, leaveActiveClass);
      } else {
        addTransitionClass(el, leaveActiveClass);
        forceReflow(el);
      }
      nextFrame(() => {
        if (el._leaveResolve !== resolve) {
          return;
        }
        removeTransitionClass(el, leaveFromClass);
        addTransitionClass(el, leaveToClass);
        if (!hasExplicitCallback(onLeave)) {
          whenTransitionEnds(el, type, leaveDuration, resolve);
        }
      });
      callHook(onLeave, [el, resolve]);
    },
    onEnterCancelled(el) {
      finishEnter(el, false, void 0, true);
      callHook(onEnterCancelled, [el]);
    },
    onAppearCancelled(el) {
      finishEnter(el, true, void 0, true);
      callHook(onAppearCancelled, [el]);
    },
    onLeaveCancelled(el) {
      finishLeave(el);
      callHook(onLeaveCancelled, [el]);
    }
  });
}
function normalizeDuration(duration) {
  if (duration == null) {
    return null;
  } else if (isObject(duration)) {
    return [NumberOf(duration.enter), NumberOf(duration.leave)];
  } else {
    const n = NumberOf(duration);
    return [n, n];
  }
}
function NumberOf(val) {
  const res = toNumber(val);
  return res;
}
function addTransitionClass(el, cls) {
  cls.split(/\s+/).forEach((c) => c && el.classList.add(c));
  (el[vtcKey] || (el[vtcKey] = /* @__PURE__ */ new Set())).add(cls);
}
function removeTransitionClass(el, cls) {
  cls.split(/\s+/).forEach((c) => c && el.classList.remove(c));
  const _vtc = el[vtcKey];
  if (_vtc) {
    _vtc.delete(cls);
    if (!_vtc.size) {
      el[vtcKey] = void 0;
    }
  }
}
function nextFrame(cb) {
  requestAnimationFrame(() => {
    requestAnimationFrame(cb);
  });
}
let endId = 0;
function whenTransitionEnds(el, expectedType, explicitTimeout, resolve) {
  const id = el._endId = ++endId;
  const resolveIfNotStale = () => {
    if (id === el._endId) {
      resolve();
    }
  };
  if (explicitTimeout != null) {
    return setTimeout(resolveIfNotStale, explicitTimeout);
  }
  const { type, timeout, propCount } = getTransitionInfo(el, expectedType);
  if (!type) {
    return resolve();
  }
  const endEvent = type + "end";
  let ended = 0;
  const end = () => {
    el.removeEventListener(endEvent, onEnd);
    resolveIfNotStale();
  };
  const onEnd = (e) => {
    if (e.target === el && ++ended >= propCount) {
      end();
    }
  };
  setTimeout(() => {
    if (ended < propCount) {
      end();
    }
  }, timeout + 1);
  el.addEventListener(endEvent, onEnd);
}
function getTransitionInfo(el, expectedType) {
  const styles = window.getComputedStyle(el);
  const getStyleProperties = (key) => (styles[key] || "").split(", ");
  const transitionDelays = getStyleProperties(`${TRANSITION}Delay`);
  const transitionDurations = getStyleProperties(`${TRANSITION}Duration`);
  const transitionTimeout = getTimeout(transitionDelays, transitionDurations);
  const animationDelays = getStyleProperties(`${ANIMATION}Delay`);
  const animationDurations = getStyleProperties(`${ANIMATION}Duration`);
  const animationTimeout = getTimeout(animationDelays, animationDurations);
  let type = null;
  let timeout = 0;
  let propCount = 0;
  if (expectedType === TRANSITION) {
    if (transitionTimeout > 0) {
      type = TRANSITION;
      timeout = transitionTimeout;
      propCount = transitionDurations.length;
    }
  } else if (expectedType === ANIMATION) {
    if (animationTimeout > 0) {
      type = ANIMATION;
      timeout = animationTimeout;
      propCount = animationDurations.length;
    }
  } else {
    timeout = Math.max(transitionTimeout, animationTimeout);
    type = timeout > 0 ? transitionTimeout > animationTimeout ? TRANSITION : ANIMATION : null;
    propCount = type ? type === TRANSITION ? transitionDurations.length : animationDurations.length : 0;
  }
  const hasTransform = type === TRANSITION && /\b(?:transform|all)(?:,|$)/.test(
    getStyleProperties(`${TRANSITION}Property`).toString()
  );
  return {
    type,
    timeout,
    propCount,
    hasTransform
  };
}
function getTimeout(delays, durations) {
  while (delays.length < durations.length) {
    delays = delays.concat(delays);
  }
  return Math.max(...durations.map((d, i) => toMs(d) + toMs(delays[i])));
}
function toMs(s) {
  if (s === "auto") return 0;
  return Number(s.slice(0, -1).replace(",", ".")) * 1e3;
}
function forceReflow(el) {
  const targetDocument = el ? el.ownerDocument : document;
  return targetDocument.body.offsetHeight;
}

function patchClass(el, value, isSVG) {
  const transitionClasses = el[vtcKey];
  if (transitionClasses) {
    value = (value ? [value, ...transitionClasses] : [...transitionClasses]).join(" ");
  }
  if (value == null) {
    el.removeAttribute("class");
  } else if (isSVG) {
    el.setAttribute("class", value);
  } else {
    el.className = value;
  }
}

const vShowOriginalDisplay = /* @__PURE__ */ Symbol("_vod");
const vShowHidden = /* @__PURE__ */ Symbol("_vsh");
const vShow = {
  // used for prop mismatch check during hydration
  name: "show",
  beforeMount(el, { value }, { transition }) {
    el[vShowOriginalDisplay] = el.style.display === "none" ? "" : el.style.display;
    if (transition && value) {
      transition.beforeEnter(el);
    } else {
      setDisplay(el, value);
    }
  },
  mounted(el, { value }, { transition }) {
    if (transition && value) {
      transition.enter(el);
    }
  },
  updated(el, { value, oldValue }, { transition }) {
    if (!value === !oldValue) return;
    if (transition) {
      if (value) {
        transition.beforeEnter(el);
        setDisplay(el, true);
        transition.enter(el);
      } else {
        transition.leave(el, () => {
          setDisplay(el, false);
        });
      }
    } else {
      setDisplay(el, value);
    }
  },
  beforeUnmount(el, { value }) {
    setDisplay(el, value);
  }
};
function setDisplay(el, value) {
  el.style.display = value ? el[vShowOriginalDisplay] : "none";
  el[vShowHidden] = !value;
}

const CSS_VAR_TEXT = /* @__PURE__ */ Symbol("");

const displayRE = /(?:^|;)\s*display\s*:/;
function patchStyle(el, prev, next) {
  const style = el.style;
  const isCssString = isString(next);
  let hasControlledDisplay = false;
  if (next && !isCssString) {
    if (prev) {
      if (!isString(prev)) {
        for (const key in prev) {
          if (next[key] == null) {
            setStyle(style, key, "");
          }
        }
      } else {
        for (const prevStyle of prev.split(";")) {
          const key = prevStyle.slice(0, prevStyle.indexOf(":")).trim();
          if (next[key] == null) {
            setStyle(style, key, "");
          }
        }
      }
    }
    for (const key in next) {
      if (key === "display") {
        hasControlledDisplay = true;
      }
      const value = next[key];
      if (value != null) {
        if (!shouldPreserveTextareaResizeStyle(
          el,
          key,
          !isString(prev) && prev ? prev[key] : void 0,
          value
        )) {
          setStyle(style, key, value);
        }
      } else {
        setStyle(style, key, "");
      }
    }
  } else {
    if (isCssString) {
      if (prev !== next) {
        const cssVarText = style[CSS_VAR_TEXT];
        if (cssVarText) {
          next += ";" + cssVarText;
        }
        style.cssText = next;
        hasControlledDisplay = displayRE.test(next);
      }
    } else if (prev) {
      el.removeAttribute("style");
    }
  }
  if (vShowOriginalDisplay in el) {
    if (!isCssString || prev !== next) {
      el[vShowOriginalDisplay] = hasControlledDisplay ? style.display : "";
    }
    if (el[vShowHidden]) {
      style.display = "none";
    }
  }
}
const importantRE = /\s*!important$/;
function setStyle(style, name, val) {
  if (isArray$1(val)) {
    val.forEach((v) => setStyle(style, name, v));
  } else {
    if (val == null) val = "";
    if (name.startsWith("--")) {
      if (importantRE.test(val)) {
        style.setProperty(name, val.replace(importantRE, ""), "important");
      } else {
        style.setProperty(name, val);
      }
    } else {
      const prefixed = autoPrefix(style, name);
      if (importantRE.test(val)) {
        style.setProperty(
          hyphenate(prefixed),
          val.replace(importantRE, ""),
          "important"
        );
      } else {
        style[prefixed] = val;
      }
    }
  }
}
const prefixes = ["Webkit", "Moz", "ms"];
const prefixCache = {};
function autoPrefix(style, rawName) {
  const cached = prefixCache[rawName];
  if (cached) {
    return cached;
  }
  let name = camelize(rawName);
  if (name !== "filter" && name in style) {
    return prefixCache[rawName] = name;
  }
  name = capitalize(name);
  for (let i = 0; i < prefixes.length; i++) {
    const prefixed = prefixes[i] + name;
    if (prefixed in style) {
      return prefixCache[rawName] = prefixed;
    }
  }
  return rawName;
}
function shouldPreserveTextareaResizeStyle(el, key, prev, next) {
  return el.tagName === "TEXTAREA" && (key === "width" || key === "height") && isString(next) && prev === next;
}

const xlinkNS = "http://www.w3.org/1999/xlink";
function patchAttr(el, key, value, isSVG, instance, isBoolean = isSpecialBooleanAttr(key)) {
  if (isSVG && key.startsWith("xlink:")) {
    if (value == null) {
      el.removeAttributeNS(xlinkNS, key.slice(6, key.length));
    } else {
      el.setAttributeNS(xlinkNS, key, value);
    }
  } else {
    if (value == null || isBoolean && !includeBooleanAttr(value)) {
      el.removeAttribute(key);
    } else {
      el.setAttribute(
        key,
        isBoolean ? "" : isSymbol(value) ? String(value) : value
      );
    }
  }
}

function patchDOMProp(el, key, value, parentComponent, attrName) {
  if (key === "innerHTML" || key === "textContent") {
    if (value != null) {
      el[key] = key === "innerHTML" ? unsafeToTrustedHTML(value) : value;
    }
    return;
  }
  const tag = el.tagName;
  if (key === "value" && tag !== "PROGRESS" && // custom elements may use _value internally
  !tag.includes("-")) {
    const oldValue = tag === "OPTION" ? el.getAttribute("value") || "" : el.value;
    const newValue = value == null ? (
      // #11647: value should be set as empty string for null and undefined,
      // but <input type="checkbox"> should be set as 'on'.
      el.type === "checkbox" ? "on" : ""
    ) : String(value);
    if (oldValue !== newValue || !("_value" in el)) {
      el.value = newValue;
    }
    if (value == null) {
      el.removeAttribute(key);
    }
    el._value = value;
    return;
  }
  let needRemove = false;
  if (value === "" || value == null) {
    const type = typeof el[key];
    if (type === "boolean") {
      value = includeBooleanAttr(value);
    } else if (value == null && type === "string") {
      value = "";
      needRemove = true;
    } else if (type === "number") {
      value = 0;
      needRemove = true;
    }
  }
  try {
    el[key] = value;
  } catch (e) {
  }
  needRemove && el.removeAttribute(attrName || key);
}

function addEventListener(el, event, handler, options) {
  el.addEventListener(event, handler, options);
}
function removeEventListener(el, event, handler, options) {
  el.removeEventListener(event, handler, options);
}
const veiKey = /* @__PURE__ */ Symbol("_vei");
function patchEvent(el, rawName, prevValue, nextValue, instance = null) {
  const invokers = el[veiKey] || (el[veiKey] = {});
  const existingInvoker = invokers[rawName];
  if (nextValue && existingInvoker) {
    existingInvoker.value = nextValue;
  } else {
    const [name, options] = parseName(rawName);
    if (nextValue) {
      const invoker = invokers[rawName] = createInvoker(
        nextValue,
        instance
      );
      addEventListener(el, name, invoker, options);
    } else if (existingInvoker) {
      removeEventListener(el, name, existingInvoker, options);
      invokers[rawName] = void 0;
    }
  }
}
const optionsModifierRE = /(Once|Passive|Capture)$/;
const optionsModifierEventRE = /^on:?(?:Once|Passive|Capture)$/;
function parseName(name) {
  let options;
  let m;
  while ((m = name.match(optionsModifierRE)) && !optionsModifierEventRE.test(name)) {
    if (!options) options = {};
    name = name.slice(0, name.length - m[1].length);
    options[m[1].toLowerCase()] = true;
  }
  const event = name[2] === ":" ? name.slice(3) : hyphenate(name.slice(2));
  return [event, options];
}
let cachedNow = 0;
const p = /* @__PURE__ */ Promise.resolve();
const getNow = () => cachedNow || (p.then(() => cachedNow = 0), cachedNow = Date.now());
function createInvoker(initialValue, instance) {
  const invoker = (e) => {
    if (!e._vts) {
      e._vts = Date.now();
    } else if (e._vts <= invoker.attached) {
      return;
    }
    const value = invoker.value;
    if (isArray$1(value)) {
      const originalStop = e.stopImmediatePropagation;
      e.stopImmediatePropagation = () => {
        originalStop.call(e);
        e._stopped = true;
      };
      const handlers = value.slice();
      const args = [e];
      for (let i = 0; i < handlers.length; i++) {
        if (e._stopped) {
          break;
        }
        const handler = handlers[i];
        if (handler) {
          callWithAsyncErrorHandling(
            handler,
            instance,
            5,
            args
          );
        }
      }
    } else {
      callWithAsyncErrorHandling(
        value,
        instance,
        5,
        [e]
      );
    }
  };
  invoker.value = initialValue;
  invoker.attached = getNow();
  return invoker;
}

const isNativeOn = (key) => key.charCodeAt(0) === 111 && key.charCodeAt(1) === 110 && // lowercase letter
key.charCodeAt(2) > 96 && key.charCodeAt(2) < 123;
const patchProp = (el, key, prevValue, nextValue, namespace, parentComponent) => {
  const isSVG = namespace === "svg";
  if (key === "class") {
    patchClass(el, nextValue, isSVG);
  } else if (key === "style") {
    patchStyle(el, prevValue, nextValue);
  } else if (isOn(key)) {
    if (!isModelListener(key)) {
      patchEvent(el, key, prevValue, nextValue, parentComponent);
    }
  } else if (key[0] === "." ? (key = key.slice(1), true) : key[0] === "^" ? (key = key.slice(1), false) : shouldSetAsProp(el, key, nextValue, isSVG)) {
    patchDOMProp(el, key, nextValue);
    if (!el.tagName.includes("-") && (key === "value" || key === "checked" || key === "selected")) {
      patchAttr(el, key, nextValue, isSVG, parentComponent, key !== "value");
    }
  } else if (
    // #11081 force set props for possible async custom element
    el._isVueCE && // #12408 check if it's declared prop or it's async custom element
    (shouldSetAsPropForVueCE(el, key) || // @ts-expect-error _def is private
    el._def.__asyncLoader && (/[A-Z]/.test(key) || !isString(nextValue)))
  ) {
    patchDOMProp(el, camelize(key), nextValue, parentComponent, key);
  } else {
    if (key === "true-value") {
      el._trueValue = nextValue;
    } else if (key === "false-value") {
      el._falseValue = nextValue;
    }
    patchAttr(el, key, nextValue, isSVG);
  }
};
function shouldSetAsProp(el, key, value, isSVG) {
  if (isSVG) {
    if (key === "innerHTML" || key === "textContent") {
      return true;
    }
    if (key in el && isNativeOn(key) && isFunction(value)) {
      return true;
    }
    return false;
  }
  if (key === "spellcheck" || key === "draggable" || key === "translate" || key === "autocorrect") {
    return false;
  }
  if (key === "sandbox" && el.tagName === "IFRAME") {
    return false;
  }
  if (key === "form") {
    return false;
  }
  if (key === "list" && el.tagName === "INPUT") {
    return false;
  }
  if (key === "type" && el.tagName === "TEXTAREA") {
    return false;
  }
  if (key === "width" || key === "height") {
    const tag = el.tagName;
    if (tag === "IMG" || tag === "VIDEO" || tag === "CANVAS" || tag === "SOURCE") {
      return false;
    }
  }
  if (isNativeOn(key) && isString(value)) {
    return false;
  }
  return key in el;
}
function shouldSetAsPropForVueCE(el, key) {
  const props = (
    // @ts-expect-error _def is private
    el._def.props
  );
  if (!props) {
    return false;
  }
  const camelKey = camelize(key);
  return Array.isArray(props) ? props.some((prop) => camelize(prop) === camelKey) : Object.keys(props).some((prop) => camelize(prop) === camelKey);
}

const positionMap = /* @__PURE__ */ new WeakMap();
const newPositionMap = /* @__PURE__ */ new WeakMap();
const moveCbKey = /* @__PURE__ */ Symbol("_moveCb");
const enterCbKey = /* @__PURE__ */ Symbol("_enterCb");
const pendingGroups = /* @__PURE__ */ new WeakMap();
const decorate = (t) => {
  delete t.props.mode;
  return t;
};
const TransitionGroupImpl = /* @__PURE__ */ decorate({
  name: "TransitionGroup",
  props: /* @__PURE__ */ extend({}, TransitionPropsValidators, {
    tag: String,
    moveClass: String
  }),
  setup(props, { slots }) {
    const instance = getCurrentInstance();
    const state = useTransitionState();
    let prevChildren;
    let children;
    let origins;
    let moves;
    const willMove = () => {
      if (moves === void 0) {
        moves = prevChildren.length > 0 && hasCSSTransform(
          prevChildren[0].el,
          instance.vnode.el,
          resolveMoveClass(props)
        );
      }
      return moves;
    };
    onUpdated(() => {
      pendingGroups.delete(instance);
      if (!willMove()) {
        prevChildren = [];
        origins = void 0;
        return;
      }
      const moveClass = resolveMoveClass(props);
      prevChildren.forEach(callPendingCbs);
      const shift = origins && getOriginShift(origins, instance.vnode.el);
      origins = void 0;
      prevChildren.forEach((c) => recordPosition(c, shift));
      const movedChildren = prevChildren.filter(applyTranslation);
      forceReflow(instance.vnode.el);
      movedChildren.forEach((c) => {
        const el = c.el;
        const style = el.style;
        addTransitionClass(el, moveClass);
        style.transform = style.webkitTransform = style.transitionDuration = "";
        const cb = el[moveCbKey] = (e) => {
          if (e && e.target !== el) {
            return;
          }
          if (!e || e.propertyName.endsWith("transform")) {
            el.removeEventListener("transitionend", cb);
            el[moveCbKey] = null;
            removeTransitionClass(el, moveClass);
          }
        };
        el.addEventListener("transitionend", cb);
      });
      prevChildren = [];
    });
    return () => {
      const rawProps = toRaw(props);
      const cssTransitionProps = resolveTransitionProps(rawProps);
      let tag = rawProps.tag || Fragment;
      prevChildren = [];
      moves = void 0;
      if (children) {
        for (let i = 0; i < children.length; i++) {
          const child = children[i];
          if (child.el && child.el instanceof Element && // Hidden v-show nodes have no previous layout box to animate from.
          !child.el[vShowHidden]) {
            prevChildren.push(child);
            setTransitionHooks(
              child,
              resolveTransitionHooks(
                child,
                cssTransitionProps,
                state,
                instance
              )
            );
            positionMap.set(child, getPosition(child.el));
          }
        }
      }
      children = slots.default ? getTransitionRawChildren(slots.default()) : [];
      for (let i = 0; i < children.length; i++) {
        const child = children[i];
        if (child.key != null) {
          setTransitionHooks(
            child,
            resolveTransitionHooks(child, cssTransitionProps, state, instance)
          );
        }
      }
      if (prevChildren.length) {
        origins = getOrigins(instance);
        pendingGroups.set(instance, willMove);
      }
      return createVNode(tag, null, children);
    };
  }
});
const TransitionGroup = TransitionGroupImpl;
function callPendingCbs(c) {
  const el = c.el;
  if (el[moveCbKey]) {
    el[moveCbKey]();
  }
  if (el[enterCbKey]) {
    el[enterCbKey]();
  }
}
function resolveMoveClass(props) {
  return props.moveClass || `${props.name || "v"}-move`;
}
function recordPosition(c, shift) {
  newPositionMap.set(c, getPosition(c.el, shift));
}
function applyTranslation(c) {
  const oldPos = positionMap.get(c);
  const newPos = newPositionMap.get(c);
  const dx = oldPos.left - newPos.left;
  const dy = oldPos.top - newPos.top;
  if (dx || dy) {
    const el = c.el;
    const s = el.style;
    const rect = el.getBoundingClientRect();
    let scaleX = 1;
    let scaleY = 1;
    if (el.offsetWidth) scaleX = rect.width / el.offsetWidth;
    if (el.offsetHeight) scaleY = rect.height / el.offsetHeight;
    if (!Number.isFinite(scaleX) || scaleX === 0) scaleX = 1;
    if (!Number.isFinite(scaleY) || scaleY === 0) scaleY = 1;
    if (Math.abs(scaleX - 1) < 0.01) scaleX = 1;
    if (Math.abs(scaleY - 1) < 0.01) scaleY = 1;
    s.transform = s.webkitTransform = `translate(${dx / scaleX}px,${dy / scaleY}px)`;
    s.transitionDuration = "0s";
    return c;
  }
}
function getPosition(el, shift) {
  const rect = el.getBoundingClientRect();
  return {
    left: rect.left - (shift ? shift.left : 0),
    top: rect.top - (shift ? shift.top : 0)
  };
}
function getOrigins(instance) {
  let origins;
  for (let group = instance.parent; group; group = group.parent) {
    const willMove = pendingGroups.get(group);
    if (willMove) {
      const item = findItem(group.vnode.el, instance.vnode.el);
      if (item) {
        (origins || (origins = [])).push(
          extend(getPosition(item), { item, willMove })
        );
      }
    }
  }
  return origins;
}
function findItem(root, node) {
  const container = root.nodeType === 1 ? root : root.parentNode;
  while (node && node.parentNode !== container) {
    node = node.parentNode;
  }
  if (node && node.nodeType === 1) {
    return node;
  }
}
function getOriginShift(origins, root) {
  const origin = origins.find((o) => o.willMove() && o.item.contains(root));
  return origin && getPosition(origin.item, origin);
}
function hasCSSTransform(el, root, moveClass) {
  const clone = el.cloneNode();
  const _vtc = el[vtcKey];
  if (_vtc) {
    _vtc.forEach((cls) => {
      cls.split(/\s+/).forEach((c) => c && clone.classList.remove(c));
    });
  }
  moveClass.split(/\s+/).forEach((c) => c && clone.classList.add(c));
  clone.style.display = "none";
  const container = root.nodeType === 1 ? root : root.parentNode;
  container.appendChild(clone);
  const { hasTransform } = getTransitionInfo(clone);
  container.removeChild(clone);
  return hasTransform;
}

const getModelAssigner = (vnode) => {
  const fn = vnode.props["onUpdate:modelValue"] || false;
  return isArray$1(fn) ? (value) => invokeArrayFns(fn, value) : fn;
};
function onCompositionStart(e) {
  e.target.composing = true;
}
function onCompositionEnd(e) {
  const target = e.target;
  if (target.composing) {
    target.composing = false;
    target.dispatchEvent(new Event("input"));
  }
}
const assignKey = /* @__PURE__ */ Symbol("_assign");
const initialValueKey = /* @__PURE__ */ Symbol("_initialValue");
function castValue(value, trim, number) {
  if (trim) value = value.trim();
  if (number) value = looseToNumber(value);
  return value;
}
const vModelText = {
  created(el, { modifiers: { lazy, trim, number } }, vnode) {
    if (el.parentNode) {
      if (el.type === "text") {
        el[initialValueKey] = el.defaultValue.replace(/[\r\n]/g, "");
      } else if (el.type === "textarea") {
        el[initialValueKey] = el.defaultValue.replace(/\r\n?/g, "\n");
      }
    }
    el[assignKey] = getModelAssigner(vnode);
    const castToNumber = number || vnode.props && vnode.props.type === "number";
    addEventListener(el, lazy ? "change" : "input", (e) => {
      if (e.target.composing) return;
      el[assignKey](castValue(el.value, trim, castToNumber));
    });
    if (trim || castToNumber) {
      addEventListener(el, "change", () => {
        el.value = castValue(el.value, trim, castToNumber);
      });
    }
    if (!lazy) {
      addEventListener(el, "compositionstart", onCompositionStart);
      addEventListener(el, "compositionend", onCompositionEnd);
      addEventListener(el, "change", onCompositionEnd);
    }
  },
  // set value on mounted so it's after min/max for type="range"
  mounted(el, { value, modifiers: { trim, number } }) {
    const newValue = value == null ? "" : value;
    const initialValue = el[initialValueKey];
    delete el[initialValueKey];
    if (initialValue !== void 0 && (el.type === "text" || el.type === "textarea") && el.value !== initialValue) {
      el[assignKey](castValue(el.value, trim, number));
    } else {
      el.value = newValue;
    }
  },
  beforeUpdate(el, { value, oldValue, modifiers: { lazy, trim, number } }, vnode) {
    el[assignKey] = getModelAssigner(vnode);
    if (el.composing) return;
    const elValue = (number || el.type === "number") && !/^0\d/.test(el.value) ? looseToNumber(el.value) : el.value;
    const newValue = value == null ? "" : value;
    if (elValue === newValue) {
      return;
    }
    const rootNode = el.getRootNode();
    if ((rootNode instanceof Document || rootNode instanceof ShadowRoot) && rootNode.activeElement === el && el.type !== "range") {
      if (lazy && value === oldValue) {
        return;
      }
      if (trim && el.value.trim() === newValue) {
        return;
      }
    }
    el.value = newValue;
  }
};
const vModelCheckbox = {
  // #4096 array checkboxes need to be deep traversed
  deep: true,
  created(el, _, vnode) {
    el[assignKey] = getModelAssigner(vnode);
    addEventListener(el, "change", () => {
      const modelValue = el._modelValue;
      const elementValue = getValue(el);
      const checked = el.checked;
      const assign = el[assignKey];
      if (isArray$1(modelValue)) {
        const index = looseIndexOf(modelValue, elementValue);
        const found = index !== -1;
        if (checked && !found) {
          assign(modelValue.concat(elementValue));
        } else if (!checked && found) {
          const filtered = [...modelValue];
          filtered.splice(index, 1);
          assign(filtered);
        }
      } else if (isSet(modelValue)) {
        const cloned = new Set(modelValue);
        if (checked) {
          cloned.add(elementValue);
        } else {
          cloned.delete(elementValue);
        }
        assign(cloned);
      } else {
        assign(getCheckboxValue(el, checked));
      }
    });
  },
  // set initial checked on mount to wait for true-value/false-value
  mounted: setChecked,
  beforeUpdate(el, binding, vnode) {
    el[assignKey] = getModelAssigner(vnode);
    setChecked(el, binding, vnode);
  }
};
function setChecked(el, { value, oldValue }, vnode) {
  el._modelValue = value;
  let checked;
  if (isArray$1(value)) {
    checked = looseIndexOf(value, vnode.props.value) > -1;
  } else if (isSet(value)) {
    checked = value.has(vnode.props.value);
  } else {
    if (value === oldValue) return;
    checked = looseEqual(value, getCheckboxValue(el, true));
  }
  if (el.checked !== checked) {
    el.checked = checked;
  }
}
const vModelSelect = {
  // <select multiple> value need to be deep traversed
  deep: true,
  created(el, { value, modifiers: { number } }, vnode) {
    el._modelValue = value;
    addEventListener(el, "change", () => {
      const selectedVal = Array.prototype.filter.call(el.options, (o) => o.selected).map(
        (o) => number ? looseToNumber(getValue(o)) : getValue(o)
      );
      const multiple = el.multiple;
      const assignedValue = multiple ? isSet(el._modelValue) ? new Set(selectedVal) : selectedVal : selectedVal[0];
      const pending = el._pendingValue = [
        multiple,
        multiple ? isArray$1(assignedValue) ? selectedVal.slice() : selectedVal : assignedValue
      ];
      try {
        el[assignKey](assignedValue);
      } finally {
        nextTick(() => {
          if (el._pendingValue === pending) {
            el._pendingValue = void 0;
          }
        });
      }
    });
    el[assignKey] = getModelAssigner(vnode);
  },
  // set value in mounted & updated because <select> relies on its children
  // <option>s.
  mounted(el, { value, modifiers: { number } }) {
    setSelected(el, value, number);
  },
  beforeUpdate(el, { value }, vnode) {
    el._modelValue = value;
    el[assignKey] = getModelAssigner(vnode);
  },
  updated(el, { value, modifiers: { number } }) {
    const pending = el._pendingValue;
    el._pendingValue = void 0;
    if (!pending || pending[0] !== el.multiple || !isSameSelectValue(value, pending[1], pending[0])) {
      setSelected(el, value, number);
    }
  }
};
function isSameSelectValue(value, assignedValue, multiple) {
  if (!multiple) return looseEqual(value, assignedValue);
  if (isArray$1(value)) return looseEqual(value, assignedValue);
  if (isSet(value)) {
    if (value.size !== assignedValue.length) return false;
    for (const item of assignedValue) {
      if (!value.has(item)) return false;
    }
    return true;
  }
  return false;
}
function setSelected(el, value, number = false) {
  const isMultiple = el.multiple;
  const isArrayValue = isArray$1(value);
  if (isMultiple && !isArrayValue && !isSet(value)) {
    return;
  }
  for (let i = 0, l = el.options.length; i < l; i++) {
    const option = el.options[i];
    const optionValue = getValue(option);
    if (isMultiple) {
      if (isArrayValue) {
        const optionType = typeof optionValue;
        if (optionType === "string" || optionType === "number") {
          option.selected = value.some((v) => String(v) === String(optionValue));
        } else {
          option.selected = looseIndexOf(value, optionValue) > -1;
        }
      } else {
        option.selected = value.has(optionValue) || number && typeof optionValue === "string" && value.has(looseToNumber(optionValue));
      }
    } else if (looseEqual(getValue(option), value)) {
      if (el.selectedIndex !== i) el.selectedIndex = i;
      return;
    }
  }
  if (!isMultiple && el.selectedIndex !== -1) {
    el.selectedIndex = -1;
  }
}
function getValue(el) {
  return "_value" in el ? el._value : el.value;
}
function getCheckboxValue(el, checked) {
  const key = checked ? "_trueValue" : "_falseValue";
  return key in el ? el[key] : checked;
}

const systemModifiers = ["ctrl", "shift", "alt", "meta"];
const modifierGuards = {
  stop: (e) => e.stopPropagation(),
  prevent: (e) => e.preventDefault(),
  self: (e) => e.target !== e.currentTarget,
  ctrl: (e) => !e.ctrlKey,
  shift: (e) => !e.shiftKey,
  alt: (e) => !e.altKey,
  meta: (e) => !e.metaKey,
  left: (e) => "button" in e && e.button !== 0,
  middle: (e) => "button" in e && e.button !== 1,
  right: (e) => "button" in e && e.button !== 2,
  exact: (e, modifiers) => systemModifiers.some((m) => e[`${m}Key`] && !modifiers.includes(m))
};
const withModifiers = (fn, modifiers) => {
  if (!fn) return fn;
  const cache = fn._withMods || (fn._withMods = {});
  const cacheKey = modifiers.join(".");
  return cache[cacheKey] || (cache[cacheKey] = ((event, ...args) => {
    for (let i = 0; i < modifiers.length; i++) {
      const guard = modifierGuards[modifiers[i]];
      if (guard && guard(event, modifiers)) return;
    }
    return fn(event, ...args);
  }));
};
const keyNames = {
  esc: "escape",
  space: " ",
  up: "arrow-up",
  left: "arrow-left",
  right: "arrow-right",
  down: "arrow-down",
  delete: "backspace"
};
const withKeys = (fn, modifiers) => {
  const cache = fn._withKeys || (fn._withKeys = {});
  const cacheKey = modifiers.join(".");
  const cached = cache[cacheKey];
  if (cached) return cached;
  const hasButtonModifier = modifiers.some((m) => m === "left" || m === "right");
  return cache[cacheKey] = ((event) => {
    if (!("key" in event)) {
      if (hasButtonModifier) {
        return fn(event);
      }
      return;
    }
    const eventKey = hyphenate(event.key);
    if (modifiers.some(
      (k) => k === eventKey || keyNames[k] === eventKey
    )) {
      return fn(event);
    }
  });
};

const rendererOptions = /* @__PURE__ */ extend({ patchProp }, nodeOps);
let renderer;
function ensureRenderer() {
  return renderer || (renderer = createRenderer(rendererOptions));
}
const createApp = ((...args) => {
  const app = ensureRenderer().createApp(...args);
  const { mount } = app;
  app.mount = (containerOrSelector) => {
    const container = normalizeContainer(containerOrSelector);
    if (!container) return;
    const component = app._component;
    if (!isFunction(component) && !component.render && !component.template) {
      component.template = container.innerHTML;
    }
    if (container.nodeType === 1) {
      container.textContent = "";
    }
    const proxy = mount(container, false, resolveRootNamespace(container));
    if (container instanceof Element) {
      container.removeAttribute("v-cloak");
      container.setAttribute("data-v-app", "");
    }
    return proxy;
  };
  return app;
});
function resolveRootNamespace(container) {
  if (container instanceof SVGElement) {
    return "svg";
  }
  if (typeof MathMLElement === "function" && container instanceof MathMLElement) {
    return "mathml";
  }
}
function normalizeContainer(container) {
  if (isString(container)) {
    const res = document.querySelector(container);
    return res;
  }
  return container;
}

/*!
 * pinia v2.3.1
 * (c) 2025 Eduardo San Martin Morote
 * @license MIT
 */

/**
 * setActivePinia must be called to handle SSR at the top of functions like
 * `fetch`, `setup`, `serverPrefetch` and others
 */
let activePinia;
/**
 * Sets or unsets the active pinia. Used in SSR and internally when calling
 * actions and getters
 *
 * @param pinia - Pinia instance
 */
// @ts-expect-error: cannot constrain the type of the return
const setActivePinia = (pinia) => (activePinia = pinia);
const piniaSymbol = (/* istanbul ignore next */ Symbol());

function isPlainObject(
// eslint-disable-next-line @typescript-eslint/no-explicit-any
o) {
    return (o &&
        typeof o === 'object' &&
        Object.prototype.toString.call(o) === '[object Object]' &&
        typeof o.toJSON !== 'function');
}
// type DeepReadonly<T> = { readonly [P in keyof T]: DeepReadonly<T[P]> }
// TODO: can we change these to numbers?
/**
 * Possible types for SubscriptionCallback
 */
var MutationType;
(function (MutationType) {
    /**
     * Direct mutation of the state:
     *
     * - `store.name = 'new name'`
     * - `store.$state.name = 'new name'`
     * - `store.list.push('new item')`
     */
    MutationType["direct"] = "direct";
    /**
     * Mutated the state with `$patch` and an object
     *
     * - `store.$patch({ name: 'newName' })`
     */
    MutationType["patchObject"] = "patch object";
    /**
     * Mutated the state with `$patch` and a function
     *
     * - `store.$patch(state => state.name = 'newName')`
     */
    MutationType["patchFunction"] = "patch function";
    // maybe reset? for $state = {} and $reset
})(MutationType || (MutationType = {}));

/**
 * Creates a Pinia instance to be used by the application
 */
function createPinia() {
    const scope = effectScope(true);
    // NOTE: here we could check the window object for a state and directly set it
    // if there is anything like it with Vue 3 SSR
    const state = scope.run(() => ref({}));
    let _p = [];
    // plugins added before calling app.use(pinia)
    let toBeInstalled = [];
    const pinia = markRaw({
        install(app) {
            // this allows calling useStore() outside of a component setup after
            // installing pinia's plugin
            setActivePinia(pinia);
            {
                pinia._a = app;
                app.provide(piniaSymbol, pinia);
                app.config.globalProperties.$pinia = pinia;
                toBeInstalled.forEach((plugin) => _p.push(plugin));
                toBeInstalled = [];
            }
        },
        use(plugin) {
            if (!this._a && true) {
                toBeInstalled.push(plugin);
            }
            else {
                _p.push(plugin);
            }
            return this;
        },
        _p,
        // it's actually undefined here
        // @ts-expect-error
        _a: null,
        _e: scope,
        _s: new Map(),
        state,
    });
    return pinia;
}

const noop$1 = () => { };
function addSubscription(subscriptions, callback, detached, onCleanup = noop$1) {
    subscriptions.push(callback);
    const removeSubscription = () => {
        const idx = subscriptions.indexOf(callback);
        if (idx > -1) {
            subscriptions.splice(idx, 1);
            onCleanup();
        }
    };
    if (!detached && getCurrentScope()) {
        onScopeDispose(removeSubscription);
    }
    return removeSubscription;
}
function triggerSubscriptions(subscriptions, ...args) {
    subscriptions.slice().forEach((callback) => {
        callback(...args);
    });
}

const fallbackRunWithContext = (fn) => fn();
/**
 * Marks a function as an action for `$onAction`
 * @internal
 */
const ACTION_MARKER = Symbol();
/**
 * Action name symbol. Allows to add a name to an action after defining it
 * @internal
 */
const ACTION_NAME = Symbol();
function mergeReactiveObjects(target, patchToApply) {
    // Handle Map instances
    if (target instanceof Map && patchToApply instanceof Map) {
        patchToApply.forEach((value, key) => target.set(key, value));
    }
    else if (target instanceof Set && patchToApply instanceof Set) {
        // Handle Set instances
        patchToApply.forEach(target.add, target);
    }
    // no need to go through symbols because they cannot be serialized anyway
    for (const key in patchToApply) {
        if (!patchToApply.hasOwnProperty(key))
            continue;
        const subPatch = patchToApply[key];
        const targetValue = target[key];
        if (isPlainObject(targetValue) &&
            isPlainObject(subPatch) &&
            target.hasOwnProperty(key) &&
            !isRef(subPatch) &&
            !isReactive(subPatch)) {
            // NOTE: here I wanted to warn about inconsistent types but it's not possible because in setup stores one might
            // start the value of a property as a certain type e.g. a Map, and then for some reason, during SSR, change that
            // to `undefined`. When trying to hydrate, we want to override the Map with `undefined`.
            target[key] = mergeReactiveObjects(targetValue, subPatch);
        }
        else {
            // @ts-expect-error: subPatch is a valid value
            target[key] = subPatch;
        }
    }
    return target;
}
const skipHydrateSymbol = /* istanbul ignore next */ Symbol();
/**
 * Returns whether a value should be hydrated
 *
 * @param obj - target variable
 * @returns true if `obj` should be hydrated
 */
function shouldHydrate(obj) {
    return !isPlainObject(obj) || !obj.hasOwnProperty(skipHydrateSymbol);
}
const { assign: assign$1 } = Object;
function isComputed(o) {
    return !!(isRef(o) && o.effect);
}
function createOptionsStore(id, options, pinia, hot) {
    const { state, actions, getters } = options;
    const initialState = pinia.state.value[id];
    let store;
    function setup() {
        if (!initialState && (true)) {
            /* istanbul ignore if */
            {
                pinia.state.value[id] = state ? state() : {};
            }
        }
        // avoid creating a state in pinia.state.value
        const localState = toRefs(pinia.state.value[id]);
        return assign$1(localState, actions, Object.keys(getters || {}).reduce((computedGetters, name) => {
            computedGetters[name] = markRaw(computed(() => {
                setActivePinia(pinia);
                // it was created just before
                const store = pinia._s.get(id);
                // @ts-expect-error
                // return getters![name].call(context, context)
                // TODO: avoid reading the getter while assigning with a global variable
                return getters[name].call(store, store);
            }));
            return computedGetters;
        }, {}));
    }
    store = createSetupStore(id, setup, options, pinia, hot, true);
    return store;
}
function createSetupStore($id, setup, options = {}, pinia, hot, isOptionsStore) {
    let scope;
    const optionsForPlugin = assign$1({ actions: {} }, options);
    // watcher options for $subscribe
    const $subscribeOptions = { deep: true };
    // internal state
    let isListening; // set to true at the end
    let isSyncListening; // set to true at the end
    let subscriptions = [];
    let actionSubscriptions = [];
    let debuggerEvents;
    const initialState = pinia.state.value[$id];
    // avoid setting the state for option stores if it is set
    // by the setup
    if (!isOptionsStore && !initialState && (true)) {
        /* istanbul ignore if */
        {
            pinia.state.value[$id] = {};
        }
    }
    // avoid triggering too many listeners
    // https://github.com/vuejs/pinia/issues/1129
    let activeListener;
    function $patch(partialStateOrMutator) {
        let subscriptionMutation;
        isListening = isSyncListening = false;
        if (typeof partialStateOrMutator === 'function') {
            partialStateOrMutator(pinia.state.value[$id]);
            subscriptionMutation = {
                type: MutationType.patchFunction,
                storeId: $id,
                events: debuggerEvents,
            };
        }
        else {
            mergeReactiveObjects(pinia.state.value[$id], partialStateOrMutator);
            subscriptionMutation = {
                type: MutationType.patchObject,
                payload: partialStateOrMutator,
                storeId: $id,
                events: debuggerEvents,
            };
        }
        const myListenerId = (activeListener = Symbol());
        nextTick().then(() => {
            if (activeListener === myListenerId) {
                isListening = true;
            }
        });
        isSyncListening = true;
        // because we paused the watcher, we need to manually call the subscriptions
        triggerSubscriptions(subscriptions, subscriptionMutation, pinia.state.value[$id]);
    }
    const $reset = isOptionsStore
        ? function $reset() {
            const { state } = options;
            const newState = state ? state() : {};
            // we use a patch to group all changes into one single subscription
            this.$patch(($state) => {
                // @ts-expect-error: FIXME: shouldn't error?
                assign$1($state, newState);
            });
        }
        : /* istanbul ignore next */
            noop$1;
    function $dispose() {
        scope.stop();
        subscriptions = [];
        actionSubscriptions = [];
        pinia._s.delete($id);
    }
    /**
     * Helper that wraps function so it can be tracked with $onAction
     * @param fn - action to wrap
     * @param name - name of the action
     */
    const action = (fn, name = '') => {
        if (ACTION_MARKER in fn) {
            fn[ACTION_NAME] = name;
            return fn;
        }
        const wrappedAction = function () {
            setActivePinia(pinia);
            const args = Array.from(arguments);
            const afterCallbackList = [];
            const onErrorCallbackList = [];
            function after(callback) {
                afterCallbackList.push(callback);
            }
            function onError(callback) {
                onErrorCallbackList.push(callback);
            }
            // @ts-expect-error
            triggerSubscriptions(actionSubscriptions, {
                args,
                name: wrappedAction[ACTION_NAME],
                store,
                after,
                onError,
            });
            let ret;
            try {
                ret = fn.apply(this && this.$id === $id ? this : store, args);
                // handle sync errors
            }
            catch (error) {
                triggerSubscriptions(onErrorCallbackList, error);
                throw error;
            }
            if (ret instanceof Promise) {
                return ret
                    .then((value) => {
                    triggerSubscriptions(afterCallbackList, value);
                    return value;
                })
                    .catch((error) => {
                    triggerSubscriptions(onErrorCallbackList, error);
                    return Promise.reject(error);
                });
            }
            // trigger after callbacks
            triggerSubscriptions(afterCallbackList, ret);
            return ret;
        };
        wrappedAction[ACTION_MARKER] = true;
        wrappedAction[ACTION_NAME] = name; // will be set later
        // @ts-expect-error: we are intentionally limiting the returned type to just Fn
        // because all the added properties are internals that are exposed through `$onAction()` only
        return wrappedAction;
    };
    const partialStore = {
        _p: pinia,
        // _s: scope,
        $id,
        $onAction: addSubscription.bind(null, actionSubscriptions),
        $patch,
        $reset,
        $subscribe(callback, options = {}) {
            const removeSubscription = addSubscription(subscriptions, callback, options.detached, () => stopWatcher());
            const stopWatcher = scope.run(() => watch(() => pinia.state.value[$id], (state) => {
                if (options.flush === 'sync' ? isSyncListening : isListening) {
                    callback({
                        storeId: $id,
                        type: MutationType.direct,
                        events: debuggerEvents,
                    }, state);
                }
            }, assign$1({}, $subscribeOptions, options)));
            return removeSubscription;
        },
        $dispose,
    };
    const store = reactive(partialStore);
    // store the partial store now so the setup of stores can instantiate each other before they are finished without
    // creating infinite loops.
    pinia._s.set($id, store);
    const runWithContext = (pinia._a && pinia._a.runWithContext) || fallbackRunWithContext;
    // TODO: idea create skipSerialize that marks properties as non serializable and they are skipped
    const setupStore = runWithContext(() => pinia._e.run(() => (scope = effectScope()).run(() => setup({ action }))));
    // overwrite existing actions to support $onAction
    for (const key in setupStore) {
        const prop = setupStore[key];
        if ((isRef(prop) && !isComputed(prop)) || isReactive(prop)) {
            // mark it as a piece of state to be serialized
            if (!isOptionsStore) {
                // in setup stores we must hydrate the state and sync pinia state tree with the refs the user just created
                if (initialState && shouldHydrate(prop)) {
                    if (isRef(prop)) {
                        prop.value = initialState[key];
                    }
                    else {
                        // probably a reactive object, lets recursively assign
                        // @ts-expect-error: prop is unknown
                        mergeReactiveObjects(prop, initialState[key]);
                    }
                }
                // transfer the ref to the pinia state to keep everything in sync
                /* istanbul ignore if */
                {
                    pinia.state.value[$id][key] = prop;
                }
            }
            // action
        }
        else if (typeof prop === 'function') {
            const actionValue = action(prop, key);
            // this a hot module replacement store because the hotUpdate method needs
            // to do it with the right context
            /* istanbul ignore if */
            {
                // @ts-expect-error
                setupStore[key] = actionValue;
            }
            // list actions so they can be used in plugins
            // @ts-expect-error
            optionsForPlugin.actions[key] = prop;
        }
        else ;
    }
    // add the state, getters, and action properties
    /* istanbul ignore if */
    {
        assign$1(store, setupStore);
        // allows retrieving reactive objects with `storeToRefs()`. Must be called after assigning to the reactive object.
        // Make `storeToRefs()` work with `reactive()` #799
        assign$1(toRaw(store), setupStore);
    }
    // use this instead of a computed with setter to be able to create it anywhere
    // without linking the computed lifespan to wherever the store is first
    // created.
    Object.defineProperty(store, '$state', {
        get: () => (pinia.state.value[$id]),
        set: (state) => {
            $patch(($state) => {
                // @ts-expect-error: FIXME: shouldn't error?
                assign$1($state, state);
            });
        },
    });
    // apply all plugins
    pinia._p.forEach((extender) => {
        /* istanbul ignore else */
        {
            assign$1(store, scope.run(() => extender({
                store: store,
                app: pinia._a,
                pinia,
                options: optionsForPlugin,
            })));
        }
    });
    // only apply hydrate to option stores with an initial state in pinia
    if (initialState &&
        isOptionsStore &&
        options.hydrate) {
        options.hydrate(store.$state, initialState);
    }
    isListening = true;
    isSyncListening = true;
    return store;
}
// allows unused stores to be tree shaken
/*! #__NO_SIDE_EFFECTS__ */
function defineStore(
// TODO: add proper types from above
idOrOptions, setup, setupOptions) {
    let id;
    let options;
    const isSetupStore = typeof setup === 'function';
    if (typeof idOrOptions === 'string') {
        id = idOrOptions;
        // the option store setup will contain the actual options in this case
        options = isSetupStore ? setupOptions : setup;
    }
    else {
        options = idOrOptions;
        id = idOrOptions.id;
    }
    function useStore(pinia, hot) {
        const hasContext = hasInjectionContext();
        pinia =
            // in test mode, ignore the argument provided as we can always retrieve a
            // pinia instance with getActivePinia()
            (pinia) ||
                (hasContext ? inject(piniaSymbol, null) : null);
        if (pinia)
            setActivePinia(pinia);
        pinia = activePinia;
        if (!pinia._s.has(id)) {
            // creating the store registers it in `pinia._s`
            if (isSetupStore) {
                createSetupStore(id, setup, options, pinia);
            }
            else {
                createOptionsStore(id, options, pinia);
            }
        }
        const store = pinia._s.get(id);
        // StoreGeneric cannot be casted towards Store
        return store;
    }
    useStore.$id = id;
    return useStore;
}

// Session-local snapshots. Never share a project or filter response under another key.
const saved = new Map();
const pending = new Map();
let lastProject = "";
function rememberProject(name) { lastProject = name; }
const dimsUrl = (project, scope = "accepted") => "/api/clip-flow?all_dims=1&scope=" + encodeURIComponent(scope) + (project ? "&project=" + encodeURIComponent(project) : "");
const projects = "/api/mining/projects", pools = "/api/mining/pools";
async function snapshot(key, apply, force = false) {
    const prev = saved.get(key);
    if (prev && Date.now() - prev.time < 300000) {
        apply(prev.data);
        if (!force && Date.now() - prev.time < 20000)
            return;
    }
    let request = pending.get(key);
    if (!request) {
        request = fetch(key, { signal: AbortSignal.timeout(20000) }).then(async (r) => {
            const data = await r.json();
            if (!r.ok || data.ok === false)
                throw new Error(data.error || "加载失败");
            const entry = { time: Date.now(), data };
            saved.set(key, entry);
            if (data.project && key === dimsUrl(""))
                saved.set(dimsUrl(data.project), entry);
            while (saved.size > 32)
                saved.delete(saved.keys().next().value);
            return data;
        }).finally(() => pending.delete(key));
        pending.set(key, request);
    }
    apply(await request);
}
function warmWarehouse() {
    for (const key of [projects, pools, dimsUrl(lastProject)])
        void snapshot(key, () => { }).catch(() => { });
}

/*!
 * vue-router v4.6.5
 * (c) 2026 Eduardo San Martin Morote
 * @license MIT
 */

//#region src/utils/env.ts
const isBrowser = typeof document !== "undefined";
/**
* Allows differentiating lazy components from functional components and vue-class-component
* @internal
*
* @param component
*/
function isRouteComponent(component) {
	return typeof component === "object" || "displayName" in component || "props" in component || "__vccOpts" in component;
}
function isESModule(obj) {
	return obj.__esModule || obj[Symbol.toStringTag] === "Module" || obj.default && isRouteComponent(obj.default);
}
const assign = Object.assign;
function applyToParams(fn, params) {
	const newParams = {};
	for (const key in params) {
		const value = params[key];
		newParams[key] = isArray(value) ? value.map(fn) : fn(value);
	}
	return newParams;
}
const noop = () => {};
/**
* Typesafe alternative to Array.isArray
* https://github.com/microsoft/TypeScript/pull/48228
*
* @internal
*/
const isArray = Array.isArray;
function mergeOptions(defaults, partialOptions) {
	const options = {};
	for (const key in defaults) options[key] = key in partialOptions ? partialOptions[key] : defaults[key];
	return options;
}

//#endregion
//#region src/encoding.ts
/**
* Encoding Rules (␣ = Space)
* - Path: ␣ " < > # ? { }
* - Query: ␣ " < > # & =
* - Hash: ␣ " < > `
*
* On top of that, the RFC3986 (https://tools.ietf.org/html/rfc3986#section-2.2)
* defines some extra characters to be encoded. Most browsers do not encode them
* in encodeURI https://github.com/whatwg/url/issues/369, so it may be safer to
* also encode `!'()*`. Leaving un-encoded only ASCII alphanumeric(`a-zA-Z0-9`)
* plus `-._~`. This extra safety should be applied to query by patching the
* string returned by encodeURIComponent encodeURI also encodes `[\]^`. `\`
* should be encoded to avoid ambiguity. Browsers (IE, FF, C) transform a `\`
* into a `/` if directly typed in. The _backtick_ (`````) should also be
* encoded everywhere because some browsers like FF encode it when directly
* written while others don't. Safari and IE don't encode ``"<>{}``` in hash.
*/
const HASH_RE = /#/g;
const AMPERSAND_RE = /&/g;
const SLASH_RE = /\//g;
const EQUAL_RE = /=/g;
const IM_RE = /\?/g;
const PLUS_RE = /\+/g;
/**
* NOTE: It's not clear to me if we should encode the + symbol in queries, it
* seems to be less flexible than not doing so and I can't find out the legacy
* systems requiring this for regular requests like text/html. In the standard,
* the encoding of the plus character is only mentioned for
* application/x-www-form-urlencoded
* (https://url.spec.whatwg.org/#urlencoded-parsing) and most browsers seems lo
* leave the plus character as is in queries. To be more flexible, we allow the
* plus character on the query, but it can also be manually encoded by the user.
*
* Resources:
* - https://url.spec.whatwg.org/#urlencoded-parsing
* - https://stackoverflow.com/questions/1634271/url-encoding-the-space-character-or-20
*/
const ENC_BRACKET_OPEN_RE = /%5B/g;
const ENC_BRACKET_CLOSE_RE = /%5D/g;
const ENC_CARET_RE = /%5E/g;
const ENC_BACKTICK_RE = /%60/g;
const ENC_CURLY_OPEN_RE = /%7B/g;
const ENC_PIPE_RE = /%7C/g;
const ENC_CURLY_CLOSE_RE = /%7D/g;
const ENC_SPACE_RE = /%20/g;
/**
* Encode characters that need to be encoded on the path, search and hash
* sections of the URL.
*
* @internal
* @param text - string to encode
* @returns encoded string
*/
function commonEncode(text) {
	return text == null ? "" : encodeURI("" + text).replace(ENC_PIPE_RE, "|").replace(ENC_BRACKET_OPEN_RE, "[").replace(ENC_BRACKET_CLOSE_RE, "]");
}
/**
* Encode characters that need to be encoded on the hash section of the URL.
*
* @param text - string to encode
* @returns encoded string
*/
function encodeHash(text) {
	return commonEncode(text).replace(ENC_CURLY_OPEN_RE, "{").replace(ENC_CURLY_CLOSE_RE, "}").replace(ENC_CARET_RE, "^");
}
/**
* Encode characters that need to be encoded query values on the query
* section of the URL.
*
* @param text - string to encode
* @returns encoded string
*/
function encodeQueryValue(text) {
	return commonEncode(text).replace(PLUS_RE, "%2B").replace(ENC_SPACE_RE, "+").replace(HASH_RE, "%23").replace(AMPERSAND_RE, "%26").replace(ENC_BACKTICK_RE, "`").replace(ENC_CURLY_OPEN_RE, "{").replace(ENC_CURLY_CLOSE_RE, "}").replace(ENC_CARET_RE, "^");
}
/**
* Like `encodeQueryValue` but also encodes the `=` character.
*
* @param text - string to encode
*/
function encodeQueryKey(text) {
	return encodeQueryValue(text).replace(EQUAL_RE, "%3D");
}
/**
* Encode characters that need to be encoded on the path section of the URL.
*
* @param text - string to encode
* @returns encoded string
*/
function encodePath(text) {
	return commonEncode(text).replace(HASH_RE, "%23").replace(IM_RE, "%3F");
}
/**
* Encode characters that need to be encoded on the path section of the URL as a
* param. This function encodes everything {@link encodePath} does plus the
* slash (`/`) character. If `text` is `null` or `undefined`, returns an empty
* string instead.
*
* @param text - string to encode
* @returns encoded string
*/
function encodeParam(text) {
	return encodePath(text).replace(SLASH_RE, "%2F");
}
function decode(text) {
	if (text == null) return null;
	try {
		return decodeURIComponent("" + text);
	} catch (err) {
	}
	return "" + text;
}

//#endregion
//#region src/location.ts
const TRAILING_SLASH_RE = /\/$/;
const removeTrailingSlash = (path) => path.replace(TRAILING_SLASH_RE, "");
/**
* Transforms a URI into a normalized history location
*
* @param parseQuery
* @param location - URI to normalize
* @param currentLocation - current absolute location. Allows resolving relative
* paths. Must start with `/`. Defaults to `/`
* @returns a normalized history location
*/
function parseURL(parseQuery$1, location, currentLocation = "/") {
	let path, query = {}, searchString = "", hash = "";
	const hashPos = location.indexOf("#");
	let searchPos = location.indexOf("?");
	searchPos = hashPos >= 0 && searchPos > hashPos ? -1 : searchPos;
	if (searchPos >= 0) {
		path = location.slice(0, searchPos);
		searchString = location.slice(searchPos, hashPos > 0 ? hashPos : location.length);
		query = parseQuery$1(searchString.slice(1));
	}
	if (hashPos >= 0) {
		path = path || location.slice(0, hashPos);
		hash = location.slice(hashPos, location.length);
	}
	path = resolveRelativePath(path != null ? path : location, currentLocation);
	return {
		fullPath: path + searchString + hash,
		path,
		query,
		hash: decode(hash)
	};
}
/**
* Stringifies a URL object
*
* @param stringifyQuery
* @param location
*/
function stringifyURL(stringifyQuery$1, location) {
	const query = location.query ? stringifyQuery$1(location.query) : "";
	return location.path + (query && "?") + query + (location.hash || "");
}
/**
* Strips off the base from the beginning of a location.pathname in a non-case-sensitive way.
*
* @param pathname - location.pathname
* @param base - base to strip off
*/
function stripBase(pathname, base) {
	if (!base || !pathname.toLowerCase().startsWith(base.toLowerCase())) return pathname;
	return pathname.slice(base.length) || "/";
}
/**
* Checks if two RouteLocation are equal. This means that both locations are
* pointing towards the same {@link RouteRecord} and that all `params`, `query`
* parameters and `hash` are the same
*
* @param stringifyQuery - A function that takes a query object of type LocationQueryRaw and returns a string representation of it.
* @param a - first {@link RouteLocation}
* @param b - second {@link RouteLocation}
*/
function isSameRouteLocation(stringifyQuery$1, a, b) {
	const aLastIndex = a.matched.length - 1;
	const bLastIndex = b.matched.length - 1;
	return aLastIndex > -1 && aLastIndex === bLastIndex && isSameRouteRecord(a.matched[aLastIndex], b.matched[bLastIndex]) && isSameRouteLocationParams(a.params, b.params) && stringifyQuery$1(a.query) === stringifyQuery$1(b.query) && a.hash === b.hash;
}
/**
* Check if two `RouteRecords` are equal. Takes into account aliases: they are
* considered equal to the `RouteRecord` they are aliasing.
*
* @param a - first {@link RouteRecord}
* @param b - second {@link RouteRecord}
*/
function isSameRouteRecord(a, b) {
	return (a.aliasOf || a) === (b.aliasOf || b);
}
function isSameRouteLocationParams(a, b) {
	if (Object.keys(a).length !== Object.keys(b).length) return false;
	for (var key in a) if (!isSameRouteLocationParamsValue(a[key], b[key])) return false;
	return true;
}
function isSameRouteLocationParamsValue(a, b) {
	return isArray(a) ? isEquivalentArray(a, b) : isArray(b) ? isEquivalentArray(b, a) : a?.valueOf() === b?.valueOf();
}
/**
* Check if two arrays are the same or if an array with one single entry is the
* same as another primitive value. Used to check query and parameters
*
* @param a - array of values
* @param b - array of values or a single value
*/
function isEquivalentArray(a, b) {
	return isArray(b) ? a.length === b.length && a.every((value, i) => value === b[i]) : a.length === 1 && a[0] === b;
}
/**
* Resolves a relative path that starts with `.`.
*
* @param to - path location we are resolving
* @param from - currentLocation.path, should start with `/`
*/
function resolveRelativePath(to, from) {
	if (to.startsWith("/")) return to;
	if (!to) return from;
	const fromSegments = from.split("/");
	const toSegments = to.split("/");
	const lastToSegment = toSegments[toSegments.length - 1];
	if (lastToSegment === ".." || lastToSegment === ".") toSegments.push("");
	let position = fromSegments.length - 1;
	let toPosition;
	let segment;
	for (toPosition = 0; toPosition < toSegments.length; toPosition++) {
		segment = toSegments[toPosition];
		if (segment === ".") continue;
		if (segment === "..") {
			if (position > 1) position--;
		} else break;
	}
	return fromSegments.slice(0, position).join("/") + "/" + toSegments.slice(toPosition).join("/");
}
/**
* Initial route location where the router is. Can be used in navigation guards
* to differentiate the initial navigation.
*
* @example
* ```js
* import { START_LOCATION } from 'vue-router'
*
* router.beforeEach((to, from) => {
*   if (from === START_LOCATION) {
*     // initial navigation
*   }
* })
* ```
*/
const START_LOCATION_NORMALIZED = {
	path: "/",
	name: void 0,
	params: {},
	query: {},
	hash: "",
	fullPath: "/",
	matched: [],
	meta: {},
	redirectedFrom: void 0
};

//#endregion
//#region src/history/common.ts
let NavigationType = /* @__PURE__ */ function(NavigationType$1) {
	NavigationType$1["pop"] = "pop";
	NavigationType$1["push"] = "push";
	return NavigationType$1;
}({});
let NavigationDirection = /* @__PURE__ */ function(NavigationDirection$1) {
	NavigationDirection$1["back"] = "back";
	NavigationDirection$1["forward"] = "forward";
	NavigationDirection$1["unknown"] = "";
	return NavigationDirection$1;
}({});
/**
* Normalizes a base by removing any trailing slash and reading the base tag if
* present.
*
* @param base - base to normalize
*/
function normalizeBase(base) {
	if (!base) if (isBrowser) {
		const baseEl = document.querySelector("base");
		base = baseEl && baseEl.getAttribute("href") || "/";
		base = base.replace(/^\w+:\/\/[^\/]+/, "");
	} else base = "/";
	if (base[0] !== "/" && base[0] !== "#") base = "/" + base;
	return removeTrailingSlash(base);
}
const BEFORE_HASH_RE = /^[^#]+#/;
function createHref(base, location) {
	return base.replace(BEFORE_HASH_RE, "#") + location;
}

//#endregion
//#region src/scrollBehavior.ts
function getElementPosition(el, offset) {
	const docRect = document.documentElement.getBoundingClientRect();
	const elRect = el.getBoundingClientRect();
	return {
		behavior: offset.behavior,
		left: elRect.left - docRect.left - (offset.left || 0),
		top: elRect.top - docRect.top - (offset.top || 0)
	};
}
const computeScrollPosition = () => ({
	left: window.scrollX,
	top: window.scrollY
});
function scrollToPosition(position) {
	let scrollToOptions;
	if ("el" in position) {
		const positionEl = position.el;
		const isIdSelector = typeof positionEl === "string" && positionEl.startsWith("#");
		const el = typeof positionEl === "string" ? isIdSelector ? document.getElementById(positionEl.slice(1)) : document.querySelector(positionEl) : positionEl;
		if (!el) {
			return;
		}
		scrollToOptions = getElementPosition(el, position);
	} else scrollToOptions = position;
	if ("scrollBehavior" in document.documentElement.style) window.scrollTo(scrollToOptions);
	else window.scrollTo(scrollToOptions.left != null ? scrollToOptions.left : window.scrollX, scrollToOptions.top != null ? scrollToOptions.top : window.scrollY);
}
function getScrollKey(path, delta) {
	return (history.state ? history.state.position - delta : -1) + path;
}
const scrollPositions = /* @__PURE__ */ new Map();
function saveScrollPosition(key, scrollPosition) {
	scrollPositions.set(key, scrollPosition);
}
function getSavedScrollPosition(key) {
	const scroll = scrollPositions.get(key);
	scrollPositions.delete(key);
	return scroll;
}
/**
* ScrollBehavior instance used by the router to compute and restore the scroll
* position when navigating.
*/

//#endregion
//#region src/types/typeGuards.ts
function isRouteLocation(route) {
	return typeof route === "string" || route && typeof route === "object";
}
function isRouteName(name) {
	return typeof name === "string" || typeof name === "symbol";
}

//#endregion
//#region src/errors.ts
/**
* Flags so we can combine them when checking for multiple errors. This is the internal version of
* {@link NavigationFailureType}.
*
* @internal
*/
let ErrorTypes = /* @__PURE__ */ function(ErrorTypes$1) {
	ErrorTypes$1[ErrorTypes$1["MATCHER_NOT_FOUND"] = 1] = "MATCHER_NOT_FOUND";
	ErrorTypes$1[ErrorTypes$1["NAVIGATION_GUARD_REDIRECT"] = 2] = "NAVIGATION_GUARD_REDIRECT";
	ErrorTypes$1[ErrorTypes$1["NAVIGATION_ABORTED"] = 4] = "NAVIGATION_ABORTED";
	ErrorTypes$1[ErrorTypes$1["NAVIGATION_CANCELLED"] = 8] = "NAVIGATION_CANCELLED";
	ErrorTypes$1[ErrorTypes$1["NAVIGATION_DUPLICATED"] = 16] = "NAVIGATION_DUPLICATED";
	return ErrorTypes$1;
}({});
const NavigationFailureSymbol = Symbol("");
({
	[ErrorTypes.MATCHER_NOT_FOUND]({ location, currentLocation }) {
		return `No match for\n ${JSON.stringify(location)}${currentLocation ? "\nwhile being at\n" + JSON.stringify(currentLocation) : ""}`;
	},
	[ErrorTypes.NAVIGATION_GUARD_REDIRECT]({ from, to }) {
		return `Redirected from "${from.fullPath}" to "${stringifyRoute(to)}" via a navigation guard.`;
	},
	[ErrorTypes.NAVIGATION_ABORTED]({ from, to }) {
		return `Navigation aborted from "${from.fullPath}" to "${to.fullPath}" via a navigation guard.`;
	},
	[ErrorTypes.NAVIGATION_CANCELLED]({ from, to }) {
		return `Navigation cancelled from "${from.fullPath}" to "${to.fullPath}" with a new navigation.`;
	},
	[ErrorTypes.NAVIGATION_DUPLICATED]({ from, to }) {
		return `Avoided redundant navigation to current location: "${from.fullPath}".`;
	}
});
/**
* Creates a typed NavigationFailure object.
* @internal
* @param type - NavigationFailureType
* @param params - { from, to }
*/
function createRouterError(type, params) {
	return assign(/* @__PURE__ */ new Error(), {
		type,
		[NavigationFailureSymbol]: true
	}, params);
}
function isNavigationFailure(error, type) {
	return error instanceof Error && NavigationFailureSymbol in error && (type == null || !!(error.type & type));
}
const propertiesToLog = [
	"params",
	"query",
	"hash"
];
function stringifyRoute(to) {
	if (typeof to === "string") return to;
	if (to.path != null) return to.path;
	const location = {};
	for (const key of propertiesToLog) if (key in to) location[key] = to[key];
	return JSON.stringify(location, null, 2);
}

//#endregion
//#region src/query.ts
/**
* Transforms a queryString into a {@link LocationQuery} object. Accept both, a
* version with the leading `?` and without Should work as URLSearchParams

* @internal
*
* @param search - search string to parse
* @returns a query object
*/
function parseQuery(search) {
	const query = {};
	if (search === "" || search === "?") return query;
	const searchParams = (search[0] === "?" ? search.slice(1) : search).split("&");
	for (let i = 0; i < searchParams.length; ++i) {
		const searchParam = searchParams[i].replace(PLUS_RE, " ");
		const eqPos = searchParam.indexOf("=");
		const key = decode(eqPos < 0 ? searchParam : searchParam.slice(0, eqPos));
		const value = eqPos < 0 ? null : decode(searchParam.slice(eqPos + 1));
		if (key in query) {
			let currentValue = query[key];
			if (!isArray(currentValue)) currentValue = query[key] = [currentValue];
			currentValue.push(value);
		} else query[key] = value;
	}
	return query;
}
/**
* Stringifies a {@link LocationQueryRaw} object. Like `URLSearchParams`, it
* doesn't prepend a `?`
*
* @internal
*
* @param query - query object to stringify
* @returns string version of the query without the leading `?`
*/
function stringifyQuery(query) {
	let search = "";
	for (let key in query) {
		const value = query[key];
		key = encodeQueryKey(key);
		if (value == null) {
			if (value !== void 0) search += (search.length ? "&" : "") + key;
			continue;
		}
		(isArray(value) ? value.map((v) => v && encodeQueryValue(v)) : [value && encodeQueryValue(value)]).forEach((value$1) => {
			if (value$1 !== void 0) {
				search += (search.length ? "&" : "") + key;
				if (value$1 != null) search += "=" + value$1;
			}
		});
	}
	return search;
}
/**
* Transforms a {@link LocationQueryRaw} into a {@link LocationQuery} by casting
* numbers into strings, removing keys with an undefined value and replacing
* undefined with null in arrays
*
* @param query - query object to normalize
* @returns a normalized query object
*/
function normalizeQuery(query) {
	const normalizedQuery = {};
	for (const key in query) {
		const value = query[key];
		if (value !== void 0) normalizedQuery[key] = isArray(value) ? value.map((v) => v == null ? null : "" + v) : value == null ? value : "" + value;
	}
	return normalizedQuery;
}

//#endregion
//#region src/injectionSymbols.ts
/**
* RouteRecord being rendered by the closest ancestor Router View. Used for
* `onBeforeRouteUpdate` and `onBeforeRouteLeave`. rvlm stands for Router View
* Location Matched
*
* @internal
*/
const matchedRouteKey = Symbol("");
/**
* Allows overriding the router view depth to control which component in
* `matched` is rendered. rvd stands for Router View Depth
*
* @internal
*/
const viewDepthKey = Symbol("");
/**
* Allows overriding the router instance returned by `useRouter` in tests. r
* stands for router
*
* @internal
*/
const routerKey = Symbol("");
/**
* Allows overriding the current route returned by `useRoute` in tests. rl
* stands for route location
*
* @internal
*/
const routeLocationKey = Symbol("");
/**
* Allows overriding the current route used by router-view. Internally this is
* used when the `route` prop is passed.
*
* @internal
*/
const routerViewLocationKey = Symbol("");

//#endregion
//#region src/utils/callbacks.ts
/**
* Create a list of callbacks that can be reset. Used to create before and after navigation guards list
*/
function useCallbacks() {
	let handlers = [];
	function add(handler) {
		handlers.push(handler);
		return () => {
			const i = handlers.indexOf(handler);
			if (i > -1) handlers.splice(i, 1);
		};
	}
	function reset() {
		handlers = [];
	}
	return {
		add,
		list: () => handlers.slice(),
		reset
	};
}
function guardToPromiseFn(guard, to, from, record, name, runWithContext = (fn) => fn()) {
	const enterCallbackArray = record && (record.enterCallbacks[name] = record.enterCallbacks[name] || []);
	return () => new Promise((resolve, reject) => {
		const next = (valid) => {
			if (valid === false) reject(createRouterError(ErrorTypes.NAVIGATION_ABORTED, {
				from,
				to
			}));
			else if (valid instanceof Error) reject(valid);
			else if (isRouteLocation(valid)) reject(createRouterError(ErrorTypes.NAVIGATION_GUARD_REDIRECT, {
				from: to,
				to: valid
			}));
			else {
				if (enterCallbackArray && record.enterCallbacks[name] === enterCallbackArray && typeof valid === "function") enterCallbackArray.push(valid);
				resolve();
			}
		};
		const guardReturn = runWithContext(() => guard.call(record && record.instances[name], to, from, next));
		let guardCall = Promise.resolve(guardReturn);
		if (guard.length < 3) guardCall = guardCall.then(next);
		guardCall.catch((err) => reject(err));
	});
}
function extractComponentsGuards(matched, guardType, to, from, runWithContext = (fn) => fn()) {
	const guards = [];
	for (const record of matched) {
		for (const name in record.components) {
			let rawComponent = record.components[name];
			if (guardType !== "beforeRouteEnter" && !record.instances[name]) continue;
			if (isRouteComponent(rawComponent)) {
				const guard = (rawComponent.__vccOpts || rawComponent)[guardType];
				guard && guards.push(guardToPromiseFn(guard, to, from, record, name, runWithContext));
			} else {
				let componentPromise = rawComponent();
				guards.push(() => componentPromise.then((resolved) => {
					if (!resolved) throw new Error(`Couldn't resolve component "${name}" at "${record.path}"`);
					const resolvedComponent = isESModule(resolved) ? resolved.default : resolved;
					record.mods[name] = resolved;
					record.components[name] = resolvedComponent;
					const guard = (resolvedComponent.__vccOpts || resolvedComponent)[guardType];
					return guard && guardToPromiseFn(guard, to, from, record, name, runWithContext)();
				}));
			}
		}
	}
	return guards;
}
/**
* Split the leaving, updating, and entering records.
* @internal
*
* @param  to - Location we are navigating to
* @param from - Location we are navigating from
*/
function extractChangingRecords(to, from) {
	const leavingRecords = [];
	const updatingRecords = [];
	const enteringRecords = [];
	const len = Math.max(from.matched.length, to.matched.length);
	for (let i = 0; i < len; i++) {
		const recordFrom = from.matched[i];
		if (recordFrom) if (to.matched.find((record) => isSameRouteRecord(record, recordFrom))) updatingRecords.push(recordFrom);
		else leavingRecords.push(recordFrom);
		const recordTo = to.matched[i];
		if (recordTo) {
			if (!from.matched.find((record) => isSameRouteRecord(record, recordTo))) enteringRecords.push(recordTo);
		}
	}
	return [
		leavingRecords,
		updatingRecords,
		enteringRecords
	];
}

/*!
 * vue-router v4.6.5
 * (c) 2026 Eduardo San Martin Morote
 * @license MIT
 */

//#region src/history/html5.ts
let createBaseLocation = () => location.protocol + "//" + location.host;
/**
* Creates a normalized history location from a window.location object
* @param base - The base path
* @param location - The window.location object
*/
function createCurrentLocation(base, location$1) {
	const { pathname, search, hash } = location$1;
	const hashPos = base.indexOf("#");
	if (hashPos > -1) {
		let slicePos = hash.includes(base.slice(hashPos)) ? base.slice(hashPos).length : 1;
		let pathFromHash = hash.slice(slicePos);
		if (pathFromHash[0] !== "/") pathFromHash = "/" + pathFromHash;
		return stripBase(pathFromHash, "");
	}
	return stripBase(pathname, base) + search + hash;
}
function useHistoryListeners(base, historyState, currentLocation, replace) {
	let listeners = [];
	let teardowns = [];
	let pauseState = null;
	const popStateHandler = ({ state }) => {
		const to = createCurrentLocation(base, location);
		const from = currentLocation.value;
		const fromState = historyState.value;
		let delta = 0;
		if (state) {
			currentLocation.value = to;
			historyState.value = state;
			if (pauseState && pauseState === from) {
				pauseState = null;
				return;
			}
			delta = fromState ? state.position - fromState.position : 0;
		} else replace(to);
		listeners.forEach((listener) => {
			listener(currentLocation.value, from, {
				delta,
				type: NavigationType.pop,
				direction: delta ? delta > 0 ? NavigationDirection.forward : NavigationDirection.back : NavigationDirection.unknown
			});
		});
	};
	function pauseListeners() {
		pauseState = currentLocation.value;
	}
	function listen(callback) {
		listeners.push(callback);
		const teardown = () => {
			const index = listeners.indexOf(callback);
			if (index > -1) listeners.splice(index, 1);
		};
		teardowns.push(teardown);
		return teardown;
	}
	function beforeUnloadListener() {
		if (document.visibilityState === "hidden") {
			const { history: history$1 } = window;
			if (!history$1.state) return;
			history$1.replaceState(assign({}, history$1.state, { scroll: computeScrollPosition() }), "");
		}
	}
	function destroy() {
		for (const teardown of teardowns) teardown();
		teardowns = [];
		window.removeEventListener("popstate", popStateHandler);
		window.removeEventListener("pagehide", beforeUnloadListener);
		document.removeEventListener("visibilitychange", beforeUnloadListener);
	}
	window.addEventListener("popstate", popStateHandler);
	window.addEventListener("pagehide", beforeUnloadListener);
	document.addEventListener("visibilitychange", beforeUnloadListener);
	return {
		pauseListeners,
		listen,
		destroy
	};
}
/**
* Creates a state object
*/
function buildState(back, current, forward, replaced = false, computeScroll = false) {
	return {
		back,
		current,
		forward,
		replaced,
		position: window.history.length,
		scroll: computeScroll ? computeScrollPosition() : null
	};
}
function useHistoryStateNavigation(base) {
	const { history: history$1, location: location$1 } = window;
	const currentLocation = { value: createCurrentLocation(base, location$1) };
	const historyState = { value: history$1.state };
	if (!historyState.value) changeLocation(currentLocation.value, {
		back: null,
		current: currentLocation.value,
		forward: null,
		position: history$1.length - 1,
		replaced: true,
		scroll: null
	}, true);
	function changeLocation(to, state, replace$1) {
		/**
		* if a base tag is provided, and we are on a normal domain, we have to
		* respect the provided `base` attribute because pushState() will use it and
		* potentially erase anything before the `#` like at
		* https://github.com/vuejs/router/issues/685 where a base of
		* `/folder/#` but a base of `/` would erase the `/folder/` section. If
		* there is no host, the `<base>` tag makes no sense and if there isn't a
		* base tag we can just use everything after the `#`.
		*/
		const hashIndex = base.indexOf("#");
		const url = hashIndex > -1 ? (location$1.host && document.querySelector("base") ? base : base.slice(hashIndex)) + to : createBaseLocation() + base + to;
		try {
			history$1[replace$1 ? "replaceState" : "pushState"](state, "", url);
			historyState.value = state;
		} catch (err) {
			console.error(err);
			location$1[replace$1 ? "replace" : "assign"](url);
		}
	}
	function replace(to, data) {
		changeLocation(to, assign({}, history$1.state, buildState(historyState.value.back, to, historyState.value.forward, true), data, { position: historyState.value.position }), true);
		currentLocation.value = to;
	}
	function push(to, data) {
		const currentState = assign({}, historyState.value, history$1.state, {
			forward: to,
			scroll: computeScrollPosition()
		});
		changeLocation(currentState.current, currentState, true);
		changeLocation(to, assign({}, buildState(currentLocation.value, to, null), { position: currentState.position + 1 }, data), false);
		currentLocation.value = to;
	}
	return {
		location: currentLocation,
		state: historyState,
		push,
		replace
	};
}
/**
* Creates an HTML5 history. Most common history for single page applications.
*
* @param base -
*/
function createWebHistory(base) {
	base = normalizeBase(base);
	const historyNavigation = useHistoryStateNavigation(base);
	const historyListeners = useHistoryListeners(base, historyNavigation.state, historyNavigation.location, historyNavigation.replace);
	function go(delta, triggerListeners = true) {
		if (!triggerListeners) historyListeners.pauseListeners();
		history.go(delta);
	}
	const routerHistory = assign({
		location: "",
		base,
		go,
		createHref: createHref.bind(null, base)
	}, historyNavigation, historyListeners);
	Object.defineProperty(routerHistory, "location", {
		enumerable: true,
		get: () => historyNavigation.location.value
	});
	Object.defineProperty(routerHistory, "state", {
		enumerable: true,
		get: () => historyNavigation.state.value
	});
	return routerHistory;
}

//#endregion
//#region src/matcher/pathTokenizer.ts
let TokenType = /* @__PURE__ */ function(TokenType$1) {
	TokenType$1[TokenType$1["Static"] = 0] = "Static";
	TokenType$1[TokenType$1["Param"] = 1] = "Param";
	TokenType$1[TokenType$1["Group"] = 2] = "Group";
	return TokenType$1;
}({});
var TokenizerState = /* @__PURE__ */ function(TokenizerState$1) {
	TokenizerState$1[TokenizerState$1["Static"] = 0] = "Static";
	TokenizerState$1[TokenizerState$1["Param"] = 1] = "Param";
	TokenizerState$1[TokenizerState$1["ParamRegExp"] = 2] = "ParamRegExp";
	TokenizerState$1[TokenizerState$1["ParamRegExpEnd"] = 3] = "ParamRegExpEnd";
	TokenizerState$1[TokenizerState$1["EscapeNext"] = 4] = "EscapeNext";
	return TokenizerState$1;
}(TokenizerState || {});
const ROOT_TOKEN = {
	type: TokenType.Static,
	value: ""
};
const VALID_PARAM_RE = /[a-zA-Z0-9_]/;
function tokenizePath(path) {
	if (!path) return [[]];
	if (path === "/") return [[ROOT_TOKEN]];
	if (!path.startsWith("/")) throw new Error(`Invalid path "${path}"`);
	function crash(message) {
		throw new Error(`ERR (${state})/"${buffer}": ${message}`);
	}
	let state = TokenizerState.Static;
	let previousState = state;
	const tokens = [];
	let segment;
	function finalizeSegment() {
		if (segment) tokens.push(segment);
		segment = [];
	}
	let i = 0;
	let char;
	let buffer = "";
	let customRe = "";
	function consumeBuffer() {
		if (!buffer) return;
		if (state === TokenizerState.Static) segment.push({
			type: TokenType.Static,
			value: buffer
		});
		else if (state === TokenizerState.Param || state === TokenizerState.ParamRegExp || state === TokenizerState.ParamRegExpEnd) {
			if (segment.length > 1 && (char === "*" || char === "+")) crash(`A repeatable param (${buffer}) must be alone in its segment. eg: '/:ids+.`);
			segment.push({
				type: TokenType.Param,
				value: buffer,
				regexp: customRe,
				repeatable: char === "*" || char === "+",
				optional: char === "*" || char === "?"
			});
		} else crash("Invalid state to consume buffer");
		buffer = "";
	}
	function addCharToBuffer() {
		buffer += char;
	}
	while (i < path.length) {
		char = path[i++];
		if (char === "\\" && state !== TokenizerState.ParamRegExp) {
			previousState = state;
			state = TokenizerState.EscapeNext;
			continue;
		}
		switch (state) {
			case TokenizerState.Static:
				if (char === "/") {
					if (buffer) consumeBuffer();
					finalizeSegment();
				} else if (char === ":") {
					consumeBuffer();
					state = TokenizerState.Param;
				} else addCharToBuffer();
				break;
			case TokenizerState.EscapeNext:
				addCharToBuffer();
				state = previousState;
				break;
			case TokenizerState.Param:
				if (char === "(") state = TokenizerState.ParamRegExp;
				else if (VALID_PARAM_RE.test(char)) addCharToBuffer();
				else {
					consumeBuffer();
					state = TokenizerState.Static;
					if (char !== "*" && char !== "?" && char !== "+") i--;
				}
				break;
			case TokenizerState.ParamRegExp:
				if (char === ")") if (customRe[customRe.length - 1] == "\\") customRe = customRe.slice(0, -1) + char;
				else state = TokenizerState.ParamRegExpEnd;
				else customRe += char;
				break;
			case TokenizerState.ParamRegExpEnd:
				consumeBuffer();
				state = TokenizerState.Static;
				if (char !== "*" && char !== "?" && char !== "+") i--;
				customRe = "";
				break;
			default:
				crash("Unknown state");
				break;
		}
	}
	if (state === TokenizerState.ParamRegExp) crash(`Unfinished custom RegExp for param "${buffer}"`);
	consumeBuffer();
	finalizeSegment();
	return tokens;
}

//#endregion
//#region src/matcher/pathParserRanker.ts
const BASE_PARAM_PATTERN = "[^/]+?";
const BASE_PATH_PARSER_OPTIONS = {
	sensitive: false,
	strict: false,
	start: true,
	end: true
};
var PathScore = /* @__PURE__ */ function(PathScore$1) {
	PathScore$1[PathScore$1["_multiplier"] = 10] = "_multiplier";
	PathScore$1[PathScore$1["Root"] = 90] = "Root";
	PathScore$1[PathScore$1["Segment"] = 40] = "Segment";
	PathScore$1[PathScore$1["SubSegment"] = 30] = "SubSegment";
	PathScore$1[PathScore$1["Static"] = 40] = "Static";
	PathScore$1[PathScore$1["Dynamic"] = 20] = "Dynamic";
	PathScore$1[PathScore$1["BonusCustomRegExp"] = 10] = "BonusCustomRegExp";
	PathScore$1[PathScore$1["BonusWildcard"] = -50] = "BonusWildcard";
	PathScore$1[PathScore$1["BonusRepeatable"] = -20] = "BonusRepeatable";
	PathScore$1[PathScore$1["BonusOptional"] = -8] = "BonusOptional";
	PathScore$1[PathScore$1["BonusStrict"] = .7000000000000001] = "BonusStrict";
	PathScore$1[PathScore$1["BonusCaseSensitive"] = .25] = "BonusCaseSensitive";
	return PathScore$1;
}(PathScore || {});
const REGEX_CHARS_RE = /[.+*?^${}()[\]/\\|]/g;
/**
* Creates a path parser from an array of Segments (a segment is an array of Tokens)
*
* @param segments - array of segments returned by tokenizePath
* @param extraOptions - optional options for the regexp
* @returns a PathParser
*/
function tokensToParser(segments, extraOptions) {
	const options = assign({}, BASE_PATH_PARSER_OPTIONS, extraOptions);
	const score = [];
	let pattern = options.start ? "^" : "";
	const keys = [];
	const hasBackreference = segments.some((segment) => segment.some((token) => token.type === TokenType.Param && /\\[1-9k]/.test(token.regexp || "")));
	for (const segment of segments) {
		const segmentScores = segment.length ? [] : [PathScore.Root];
		if (options.strict && !segment.length) pattern += "/";
		for (let tokenIndex = 0; tokenIndex < segment.length; tokenIndex++) {
			const token = segment[tokenIndex];
			let subSegmentScore = PathScore.Segment + (options.sensitive ? PathScore.BonusCaseSensitive : 0);
			if (token.type === TokenType.Static) {
				if (!tokenIndex) pattern += "/";
				pattern += token.value.replace(REGEX_CHARS_RE, "\\$&");
				subSegmentScore += PathScore.Static;
			} else if (token.type === TokenType.Param) {
				const { value, repeatable, optional, regexp } = token;
				keys.push({
					name: value,
					repeatable,
					optional
				});
				const re$1 = regexp ? regexp : BASE_PARAM_PATTERN;
				if (re$1 !== BASE_PARAM_PATTERN) {
					subSegmentScore += PathScore.BonusCustomRegExp;
					try {
						`${re$1}`;
					} catch (err) {
						throw new Error(`Invalid custom RegExp for param "${value}" (${re$1}): ` + err.message);
					}
				}
				let subPattern = repeatable ? `((?:${re$1})(?:/(?:${re$1}))*)` : `(${re$1})`;
				const next = segment[tokenIndex + 1];
				const afterNext = segment[tokenIndex + 2];
				if (!hasBackreference && !regexp && !repeatable && afterNext && afterNext.type === TokenType.Param && !afterNext.regexp && next.type === TokenType.Static) subPattern = `([^/](?:(?!${next.value.replace(REGEX_CHARS_RE, "\\$&")})[^/])*)`;
				if (!tokenIndex) subPattern = optional && segment.length < 2 ? `(?:/${subPattern})` : "/" + subPattern;
				if (optional) subPattern += "?";
				pattern += subPattern;
				subSegmentScore += PathScore.Dynamic;
				if (optional) subSegmentScore += PathScore.BonusOptional;
				if (repeatable) subSegmentScore += PathScore.BonusRepeatable;
				if (re$1 === ".*") subSegmentScore += PathScore.BonusWildcard;
			}
			segmentScores.push(subSegmentScore);
		}
		score.push(segmentScores);
	}
	if (options.strict && options.end) {
		const i = score.length - 1;
		score[i][score[i].length - 1] += PathScore.BonusStrict;
	}
	if (!options.strict) pattern += "/?";
	if (options.end) pattern += "$";
	else if (options.strict && !pattern.endsWith("/")) pattern += "(?:/|$)";
	const re = new RegExp(pattern, options.sensitive ? "" : "i");
	function parse(path) {
		const match = path.match(re);
		const params = {};
		if (!match) return null;
		for (let i = 1; i < match.length; i++) {
			const value = match[i] || "";
			const key = keys[i - 1];
			params[key.name] = value && key.repeatable ? value.split("/") : value;
		}
		return params;
	}
	function stringify(params) {
		let path = "";
		let avoidDuplicatedSlash = false;
		for (const segment of segments) {
			if (!avoidDuplicatedSlash || !path.endsWith("/")) path += "/";
			avoidDuplicatedSlash = false;
			for (const token of segment) if (token.type === TokenType.Static) path += token.value;
			else if (token.type === TokenType.Param) {
				const { value, repeatable, optional } = token;
				const param = value in params ? params[value] : "";
				if (isArray(param) && !repeatable) throw new Error(`Provided param "${value}" is an array but it is not repeatable (* or + modifiers)`);
				const text = isArray(param) ? param.join("/") : param;
				if (!text) if (optional) {
					if (segment.length < 2) if (path.endsWith("/")) path = path.slice(0, -1);
					else avoidDuplicatedSlash = true;
				} else throw new Error(`Missing required param "${value}"`);
				path += text;
			}
		}
		return path || "/";
	}
	return {
		re,
		score,
		keys,
		parse,
		stringify
	};
}
/**
* Compares an array of numbers as used in PathParser.score and returns a
* number. This function can be used to `sort` an array
*
* @param a - first array of numbers
* @param b - second array of numbers
* @returns 0 if both are equal, < 0 if a should be sorted first, > 0 if b
* should be sorted first
*/
function compareScoreArray(a, b) {
	let i = 0;
	while (i < a.length && i < b.length) {
		const diff = b[i] - a[i];
		if (diff) return diff;
		i++;
	}
	if (a.length < b.length) return a.length === 1 && a[0] === PathScore.Static + PathScore.Segment ? -1 : 1;
	else if (a.length > b.length) return b.length === 1 && b[0] === PathScore.Static + PathScore.Segment ? 1 : -1;
	return 0;
}
/**
* Compare function that can be used with `sort` to sort an array of PathParser
*
* @param a - first PathParser
* @param b - second PathParser
* @returns 0 if both are equal, < 0 if a should be sorted first, > 0 if b
*/
function comparePathParserScore(a, b) {
	let i = 0;
	const aScore = a.score;
	const bScore = b.score;
	while (i < aScore.length && i < bScore.length) {
		const comp = compareScoreArray(aScore[i], bScore[i]);
		if (comp) return comp;
		i++;
	}
	if (Math.abs(bScore.length - aScore.length) === 1) {
		if (isLastScoreNegative(aScore)) return 1;
		if (isLastScoreNegative(bScore)) return -1;
	}
	return bScore.length - aScore.length;
}
/**
* This allows detecting splats at the end of a path: /home/:id(.*)*
*
* @param score - score to check
* @returns true if the last entry is negative
*/
function isLastScoreNegative(score) {
	const last = score[score.length - 1];
	return score.length > 0 && last[last.length - 1] < 0;
}
const PATH_PARSER_OPTIONS_DEFAULTS = {
	strict: false,
	end: true,
	sensitive: false
};

//#endregion
//#region src/matcher/pathMatcher.ts
function createRouteRecordMatcher(record, parent, options) {
	const parser = tokensToParser(tokenizePath(record.path), options);
	const matcher = assign(parser, {
		record,
		parent,
		children: [],
		alias: []
	});
	if (parent) {
		if (!matcher.record.aliasOf === !parent.record.aliasOf) parent.children.push(matcher);
	}
	return matcher;
}

//#endregion
//#region src/matcher/index.ts
/**
* Creates a Router Matcher.
*
* @internal
* @param routes - array of initial routes
* @param globalOptions - global route options
*/
function createRouterMatcher(routes, globalOptions) {
	const matchers = [];
	const matcherMap = /* @__PURE__ */ new Map();
	globalOptions = mergeOptions(PATH_PARSER_OPTIONS_DEFAULTS, globalOptions);
	function getRecordMatcher(name) {
		return matcherMap.get(name);
	}
	function addRoute(record, parent, originalRecord) {
		const isRootAdd = !originalRecord;
		const mainNormalizedRecord = normalizeRouteRecord(record);
		mainNormalizedRecord.aliasOf = originalRecord && originalRecord.record;
		const options = mergeOptions(globalOptions, record);
		const normalizedRecords = [mainNormalizedRecord];
		if ("alias" in record) {
			const aliases = typeof record.alias === "string" ? [record.alias] : record.alias;
			for (const alias of aliases) normalizedRecords.push(normalizeRouteRecord(assign({}, mainNormalizedRecord, {
				components: originalRecord ? originalRecord.record.components : mainNormalizedRecord.components,
				path: alias,
				aliasOf: originalRecord ? originalRecord.record : mainNormalizedRecord
			})));
		}
		let matcher;
		let originalMatcher;
		for (const normalizedRecord of normalizedRecords) {
			const { path } = normalizedRecord;
			if (parent && path[0] !== "/") {
				const parentPath = parent.record.path;
				const connectingSlash = parentPath[parentPath.length - 1] === "/" ? "" : "/";
				normalizedRecord.path = parent.record.path + (path && connectingSlash + path);
			}
			matcher = createRouteRecordMatcher(normalizedRecord, parent, options);
			if (originalRecord) {
				originalRecord.alias.push(matcher);
			} else {
				originalMatcher = originalMatcher || matcher;
				if (originalMatcher !== matcher) originalMatcher.alias.push(matcher);
				if (isRootAdd && record.name && !isAliasRecord(matcher)) {
					removeRoute(record.name);
				}
			}
			if (isMatchable(matcher)) insertMatcher(matcher);
			if (mainNormalizedRecord.children) {
				const children = mainNormalizedRecord.children;
				for (let i = 0; i < children.length; i++) addRoute(children[i], matcher, originalRecord && originalRecord.children[i]);
			}
			originalRecord = originalRecord || matcher;
		}
		return originalMatcher ? () => {
			removeRoute(originalMatcher);
		} : noop;
	}
	function removeRoute(matcherRef) {
		if (isRouteName(matcherRef)) {
			const matcher = matcherMap.get(matcherRef);
			if (matcher) {
				matcherMap.delete(matcherRef);
				matchers.splice(matchers.indexOf(matcher), 1);
				matcher.children.forEach(removeRoute);
				matcher.alias.forEach(removeRoute);
			}
		} else {
			const index = matchers.indexOf(matcherRef);
			if (index > -1) {
				matchers.splice(index, 1);
				if (matcherRef.record.name) matcherMap.delete(matcherRef.record.name);
				matcherRef.children.forEach(removeRoute);
				matcherRef.alias.forEach(removeRoute);
			}
		}
	}
	function getRoutes() {
		return matchers;
	}
	function insertMatcher(matcher) {
		const index = findInsertionIndex(matcher, matchers);
		matchers.splice(index, 0, matcher);
		if (matcher.record.name && !isAliasRecord(matcher)) matcherMap.set(matcher.record.name, matcher);
	}
	function resolve(location$1, currentLocation) {
		let matcher;
		let params = {};
		let path;
		let name;
		if ("name" in location$1 && location$1.name) {
			matcher = matcherMap.get(location$1.name);
			if (!matcher) throw createRouterError(ErrorTypes.MATCHER_NOT_FOUND, { location: location$1 });
			name = matcher.record.name;
			params = assign(pickParams(currentLocation.params, matcher.keys.filter((k) => !k.optional).concat(matcher.parent ? matcher.parent.keys.filter((k) => k.optional) : []).map((k) => k.name)), location$1.params && pickParams(location$1.params, matcher.keys.map((k) => k.name)));
			path = matcher.stringify(params);
		} else if (location$1.path != null) {
			path = location$1.path;
			matcher = matchers.find((m) => m.re.test(path));
			if (matcher) {
				params = matcher.parse(path);
				name = matcher.record.name;
			}
		} else {
			matcher = currentLocation.name ? matcherMap.get(currentLocation.name) : matchers.find((m) => m.re.test(currentLocation.path));
			if (!matcher) throw createRouterError(ErrorTypes.MATCHER_NOT_FOUND, {
				location: location$1,
				currentLocation
			});
			name = matcher.record.name;
			params = assign({}, currentLocation.params, location$1.params);
			path = matcher.stringify(params);
		}
		const matched = [];
		let parentMatcher = matcher;
		while (parentMatcher) {
			matched.unshift(parentMatcher.record);
			parentMatcher = parentMatcher.parent;
		}
		return {
			name,
			path,
			params,
			matched,
			meta: mergeMetaFields(matched)
		};
	}
	routes.forEach((route) => addRoute(route));
	function clearRoutes() {
		matchers.length = 0;
		matcherMap.clear();
	}
	return {
		addRoute,
		resolve,
		removeRoute,
		clearRoutes,
		getRoutes,
		getRecordMatcher
	};
}
/**
* Picks an object param to contain only specified keys.
*
* @param params - params object to pick from
* @param keys - keys to pick
*/
function pickParams(params, keys) {
	const newParams = {};
	for (const key of keys) if (key in params) newParams[key] = params[key];
	return newParams;
}
/**
* Normalizes a RouteRecordRaw. Creates a copy
*
* @param record
* @returns the normalized version
*/
function normalizeRouteRecord(record) {
	const normalized = {
		path: record.path,
		redirect: record.redirect,
		name: record.name,
		meta: record.meta || {},
		aliasOf: record.aliasOf,
		beforeEnter: record.beforeEnter,
		props: normalizeRecordProps(record),
		children: record.children || [],
		instances: {},
		leaveGuards: /* @__PURE__ */ new Set(),
		updateGuards: /* @__PURE__ */ new Set(),
		enterCallbacks: {},
		components: "components" in record ? record.components || null : record.component && { default: record.component }
	};
	Object.defineProperty(normalized, "mods", { value: {} });
	return normalized;
}
/**
* Normalize the optional `props` in a record to always be an object similar to
* components. Also accept a boolean for components.
* @param record
*/
function normalizeRecordProps(record) {
	const propsObject = {};
	const props = record.props || false;
	if ("component" in record) propsObject.default = props;
	else for (const name in record.components) propsObject[name] = typeof props === "object" ? props[name] : props;
	return propsObject;
}
/**
* Checks if a record or any of its parent is an alias
* @param record
*/
function isAliasRecord(record) {
	while (record) {
		if (record.record.aliasOf) return true;
		record = record.parent;
	}
	return false;
}
/**
* Merge meta fields of an array of records
*
* @param matched - array of matched records
*/
function mergeMetaFields(matched) {
	return matched.reduce((meta, record) => assign(meta, record.meta), {});
}
/**
* Performs a binary search to find the correct insertion index for a new matcher.
*
* Matchers are primarily sorted by their score. If scores are tied then we also consider parent/child relationships,
* with descendants coming before ancestors. If there's still a tie, new routes are inserted after existing routes.
*
* @param matcher - new matcher to be inserted
* @param matchers - existing matchers
*/
function findInsertionIndex(matcher, matchers) {
	let lower = 0;
	let upper = matchers.length;
	while (lower !== upper) {
		const mid = lower + upper >> 1;
		if (comparePathParserScore(matcher, matchers[mid]) < 0) upper = mid;
		else lower = mid + 1;
	}
	const insertionAncestor = getInsertionAncestor(matcher);
	if (insertionAncestor) {
		upper = matchers.lastIndexOf(insertionAncestor, upper - 1);
	}
	return upper;
}
function getInsertionAncestor(matcher) {
	let ancestor = matcher;
	while (ancestor = ancestor.parent) if (isMatchable(ancestor) && comparePathParserScore(matcher, ancestor) === 0) return ancestor;
}
/**
* Checks if a matcher can be reachable. This means if it's possible to reach it as a route. For example, routes without
* a component, or name, or redirect, are just used to group other routes.
* @param matcher
* @param matcher.record record of the matcher
* @returns
*/
function isMatchable({ record }) {
	return !!(record.name || record.components && Object.keys(record.components).length || record.redirect);
}

//#endregion
//#region src/RouterLink.ts
/**
* Returns the internal behavior of a {@link RouterLink} without the rendering part.
*
* @param props - a `to` location and an optional `replace` flag
*/
function useLink(props) {
	const router = inject(routerKey);
	const currentRoute = inject(routeLocationKey);
	const route = computed(() => {
		const to = unref(props.to);
		return router.resolve(to);
	});
	const activeRecordIndex = computed(() => {
		const { matched } = route.value;
		const { length } = matched;
		const routeMatched = matched[length - 1];
		const currentMatched = currentRoute.matched;
		if (!routeMatched || !currentMatched.length) return -1;
		const index = currentMatched.findIndex(isSameRouteRecord.bind(null, routeMatched));
		if (index > -1) return index;
		const parentRecordPath = getOriginalPath(matched[length - 2]);
		return length > 1 && getOriginalPath(routeMatched) === parentRecordPath && currentMatched[currentMatched.length - 1].path !== parentRecordPath ? currentMatched.findIndex(isSameRouteRecord.bind(null, matched[length - 2])) : index;
	});
	const isActive = computed(() => activeRecordIndex.value > -1 && includesParams(currentRoute.params, route.value.params));
	const isExactActive = computed(() => activeRecordIndex.value > -1 && activeRecordIndex.value === currentRoute.matched.length - 1 && isSameRouteLocationParams(currentRoute.params, route.value.params));
	function navigate(e = {}) {
		if (guardEvent(e)) {
			const p = router[unref(props.replace) ? "replace" : "push"](unref(props.to)).catch(noop);
			if (props.viewTransition && typeof document !== "undefined" && "startViewTransition" in document) document.startViewTransition(() => p);
			return p;
		}
		return Promise.resolve();
	}
	/**
	* NOTE: update {@link _RouterLinkI}'s `$slots` type when updating this
	*/
	return {
		route,
		href: computed(() => route.value.href),
		isActive,
		isExactActive,
		navigate
	};
}
function preferSingleVNode(vnodes) {
	return vnodes.length === 1 ? vnodes[0] : vnodes;
}
const RouterLinkImpl = /* @__PURE__ */ defineComponent({
	name: "RouterLink",
	compatConfig: { MODE: 3 },
	props: {
		to: {
			type: [String, Object],
			required: true
		},
		replace: Boolean,
		activeClass: String,
		exactActiveClass: String,
		custom: Boolean,
		ariaCurrentValue: {
			type: String,
			default: "page"
		},
		viewTransition: Boolean
	},
	useLink,
	setup(props, { slots }) {
		const link = reactive(useLink(props));
		const { options } = inject(routerKey);
		const elClass = computed(() => ({
			[getLinkClass(props.activeClass, options.linkActiveClass, "router-link-active")]: link.isActive,
			[getLinkClass(props.exactActiveClass, options.linkExactActiveClass, "router-link-exact-active")]: link.isExactActive
		}));
		return () => {
			const children = slots.default && preferSingleVNode(slots.default(link));
			return props.custom ? children : h("a", {
				"aria-current": link.isExactActive ? props.ariaCurrentValue : null,
				href: link.href,
				onClick: link.navigate,
				class: elClass.value
			}, children);
		};
	}
});
/**
* Component to render a link that triggers a navigation on click.
*/
const RouterLink = RouterLinkImpl;
function guardEvent(e) {
	if (e.metaKey || e.altKey || e.ctrlKey || e.shiftKey) return;
	if (e.defaultPrevented) return;
	if (e.button !== void 0 && e.button !== 0) return;
	if (e.currentTarget && e.currentTarget.getAttribute) {
		const target = e.currentTarget.getAttribute("target");
		if (/\b_blank\b/i.test(target)) return;
	}
	if (e.preventDefault) e.preventDefault();
	return true;
}
function includesParams(outer, inner) {
	for (const key in inner) {
		const innerValue = inner[key];
		const outerValue = outer[key];
		if (typeof innerValue === "string") {
			if (innerValue !== outerValue) return false;
		} else if (!isArray(outerValue) || outerValue.length !== innerValue.length || innerValue.some((value, i) => value.valueOf() !== outerValue[i].valueOf())) return false;
	}
	return true;
}
/**
* Get the original path value of a record by following its aliasOf
* @param record
*/
function getOriginalPath(record) {
	return record ? record.aliasOf ? record.aliasOf.path : record.path : "";
}
/**
* Utility class to get the active class based on defaults.
* @param propClass
* @param globalClass
* @param defaultClass
*/
const getLinkClass = (propClass, globalClass, defaultClass) => propClass != null ? propClass : globalClass != null ? globalClass : defaultClass;

//#endregion
//#region src/RouterView.ts
const RouterViewImpl = /* @__PURE__ */ defineComponent({
	name: "RouterView",
	inheritAttrs: false,
	props: {
		name: {
			type: String,
			default: "default"
		},
		route: Object
	},
	compatConfig: { MODE: 3 },
	setup(props, { attrs, slots }) {
		const injectedRoute = inject(routerViewLocationKey);
		const routeToDisplay = computed(() => props.route || injectedRoute.value);
		const injectedDepth = inject(viewDepthKey, 0);
		const depth = computed(() => {
			let initialDepth = unref(injectedDepth);
			const { matched } = routeToDisplay.value;
			let matchedRoute;
			while ((matchedRoute = matched[initialDepth]) && !matchedRoute.components) initialDepth++;
			return initialDepth;
		});
		const matchedRouteRef = computed(() => routeToDisplay.value.matched[depth.value]);
		provide(viewDepthKey, computed(() => depth.value + 1));
		provide(matchedRouteKey, matchedRouteRef);
		provide(routerViewLocationKey, routeToDisplay);
		const viewRef = ref();
		watch(() => [
			viewRef.value,
			matchedRouteRef.value,
			props.name
		], ([instance, to, name], [oldInstance, from, oldName]) => {
			if (to) {
				to.instances[name] = instance;
				if (from && from !== to && instance && instance === oldInstance) {
					if (!to.leaveGuards.size) to.leaveGuards = from.leaveGuards;
					if (!to.updateGuards.size) to.updateGuards = from.updateGuards;
				}
			}
			if (instance && to && (!from || !isSameRouteRecord(to, from) || !oldInstance)) (to.enterCallbacks[name] || []).forEach((callback) => callback(instance));
		}, { flush: "post" });
		return () => {
			const route = routeToDisplay.value;
			const currentName = props.name;
			const matchedRoute = matchedRouteRef.value;
			const ViewComponent = matchedRoute && matchedRoute.components[currentName];
			if (!ViewComponent) return normalizeSlot(slots.default, {
				Component: ViewComponent,
				route
			});
			const routePropsOption = matchedRoute.props[currentName];
			const routeProps = routePropsOption ? routePropsOption === true ? route.params : typeof routePropsOption === "function" ? routePropsOption(route) : routePropsOption : null;
			const onVnodeUnmounted = (vnode) => {
				if (vnode.component.isUnmounted) matchedRoute.instances[currentName] = null;
			};
			const component = h(ViewComponent, assign({}, routeProps, attrs, {
				onVnodeUnmounted,
				ref: viewRef
			}));
			return normalizeSlot(slots.default, {
				Component: component,
				route
			}) || component;
		};
	}
});
function normalizeSlot(slot, data) {
	if (!slot) return null;
	const slotContent = slot(data);
	return slotContent.length === 1 ? slotContent[0] : slotContent;
}
/**
* Component to display the current route the user is at.
*/
const RouterView = RouterViewImpl;

//#endregion
//#region src/router.ts
/**
* Creates a Router instance that can be used by a Vue app.
*
* @param options - {@link RouterOptions}
*/
function createRouter(options) {
	const matcher = createRouterMatcher(options.routes, options);
	const parseQuery$1 = options.parseQuery || parseQuery;
	const stringifyQuery$1 = options.stringifyQuery || stringifyQuery;
	const routerHistory = options.history;
	const beforeGuards = useCallbacks();
	const beforeResolveGuards = useCallbacks();
	const afterGuards = useCallbacks();
	const currentRoute = shallowRef(START_LOCATION_NORMALIZED);
	let pendingLocation = START_LOCATION_NORMALIZED;
	if (isBrowser && options.scrollBehavior && "scrollRestoration" in history) history.scrollRestoration = "manual";
	const normalizeParams = applyToParams.bind(null, (paramValue) => "" + paramValue);
	const encodeParams = applyToParams.bind(null, encodeParam);
	const decodeParams = applyToParams.bind(null, decode);
	function addRoute(parentOrRoute, route) {
		let parent;
		let record;
		if (isRouteName(parentOrRoute)) {
			parent = matcher.getRecordMatcher(parentOrRoute);
			record = route;
		} else record = parentOrRoute;
		return matcher.addRoute(record, parent);
	}
	function removeRoute(name) {
		const recordMatcher = matcher.getRecordMatcher(name);
		if (recordMatcher) matcher.removeRoute(recordMatcher);
	}
	function getRoutes() {
		return matcher.getRoutes().map((routeMatcher) => routeMatcher.record);
	}
	function hasRoute(name) {
		return !!matcher.getRecordMatcher(name);
	}
	function resolve(rawLocation, currentLocation) {
		currentLocation = assign({}, currentLocation || currentRoute.value);
		if (typeof rawLocation === "string") {
			const locationNormalized = parseURL(parseQuery$1, rawLocation, currentLocation.path);
			const matchedRoute$1 = matcher.resolve({ path: locationNormalized.path }, currentLocation);
			const href$1 = routerHistory.createHref(locationNormalized.fullPath);
			return assign(locationNormalized, matchedRoute$1, {
				params: decodeParams(matchedRoute$1.params),
				hash: decode(locationNormalized.hash),
				redirectedFrom: void 0,
				href: href$1
			});
		}
		let matcherLocation;
		if (rawLocation.path != null) {
			matcherLocation = assign({}, rawLocation, { path: parseURL(parseQuery$1, rawLocation.path, currentLocation.path).path });
		} else {
			const targetParams = assign({}, rawLocation.params);
			for (const key in targetParams) if (targetParams[key] == null) delete targetParams[key];
			matcherLocation = assign({}, rawLocation, { params: encodeParams(targetParams) });
			currentLocation.params = encodeParams(currentLocation.params);
		}
		const matchedRoute = matcher.resolve(matcherLocation, currentLocation);
		const hash = rawLocation.hash || "";
		matchedRoute.params = normalizeParams(decodeParams(matchedRoute.params));
		const fullPath = stringifyURL(stringifyQuery$1, assign({}, rawLocation, {
			hash: encodeHash(hash),
			path: matchedRoute.path
		}));
		const href = routerHistory.createHref(fullPath);
		return assign({
			fullPath,
			hash,
			query: stringifyQuery$1 === stringifyQuery ? normalizeQuery(rawLocation.query) : rawLocation.query || {}
		}, matchedRoute, {
			redirectedFrom: void 0,
			href
		});
	}
	function locationAsObject(to) {
		return typeof to === "string" ? parseURL(parseQuery$1, to, currentRoute.value.path) : assign({}, to);
	}
	function checkCanceledNavigation(to, from) {
		if (pendingLocation !== to) return createRouterError(ErrorTypes.NAVIGATION_CANCELLED, {
			from,
			to
		});
	}
	function push(to) {
		return pushWithRedirect(to);
	}
	function replace(to) {
		return push(assign(locationAsObject(to), { replace: true }));
	}
	function handleRedirectRecord(to, from) {
		const lastMatched = to.matched[to.matched.length - 1];
		if (lastMatched && lastMatched.redirect) {
			const { redirect } = lastMatched;
			let newTargetLocation = typeof redirect === "function" ? redirect(to, from) : redirect;
			if (typeof newTargetLocation === "string") {
				newTargetLocation = newTargetLocation.includes("?") || newTargetLocation.includes("#") ? newTargetLocation = locationAsObject(newTargetLocation) : { path: newTargetLocation };
				newTargetLocation.params = {};
			}
			return assign({
				query: to.query,
				hash: to.hash,
				params: newTargetLocation.path != null ? {} : to.params
			}, newTargetLocation);
		}
	}
	function pushWithRedirect(to, redirectedFrom) {
		const targetLocation = pendingLocation = resolve(to);
		const from = currentRoute.value;
		const data = to.state;
		const force = to.force;
		const replace$1 = to.replace === true;
		const shouldRedirect = handleRedirectRecord(targetLocation, from);
		if (shouldRedirect) return pushWithRedirect(assign(locationAsObject(shouldRedirect), {
			state: typeof shouldRedirect === "object" ? assign({}, data, shouldRedirect.state) : data,
			force,
			replace: replace$1
		}), redirectedFrom || targetLocation);
		const toLocation = targetLocation;
		toLocation.redirectedFrom = redirectedFrom;
		let failure;
		if (!force && isSameRouteLocation(stringifyQuery$1, from, targetLocation)) {
			failure = createRouterError(ErrorTypes.NAVIGATION_DUPLICATED, {
				to: toLocation,
				from
			});
			handleScroll(from, from, true, false);
		}
		return (failure ? Promise.resolve(failure) : navigate(toLocation, from)).catch((error) => isNavigationFailure(error) ? isNavigationFailure(error, ErrorTypes.NAVIGATION_GUARD_REDIRECT) ? error : markAsReady(error) : triggerError(error, toLocation, from)).then((failure$1) => {
			if (failure$1) {
				if (isNavigationFailure(failure$1, ErrorTypes.NAVIGATION_GUARD_REDIRECT)) {
					return pushWithRedirect(assign({ replace: replace$1 }, locationAsObject(failure$1.to), {
						state: typeof failure$1.to === "object" ? assign({}, data, failure$1.to.state) : data,
						force
					}), redirectedFrom || toLocation);
				}
			} else failure$1 = finalizeNavigation(toLocation, from, true, replace$1, data);
			triggerAfterEach(toLocation, from, failure$1);
			return failure$1;
		});
	}
	/**
	* Helper to reject and skip all navigation guards if a new navigation happened
	* @param to
	* @param from
	*/
	function checkCanceledNavigationAndReject(to, from) {
		const error = checkCanceledNavigation(to, from);
		return error ? Promise.reject(error) : Promise.resolve();
	}
	function runWithContext(fn) {
		const app = installedApps.values().next().value;
		return app && typeof app.runWithContext === "function" ? app.runWithContext(fn) : fn();
	}
	function navigate(to, from) {
		let guards;
		const [leavingRecords, updatingRecords, enteringRecords] = extractChangingRecords(to, from);
		guards = extractComponentsGuards(leavingRecords.reverse(), "beforeRouteLeave", to, from);
		for (const record of leavingRecords) record.leaveGuards.forEach((guard) => {
			guards.push(guardToPromiseFn(guard, to, from));
		});
		const canceledNavigationCheck = checkCanceledNavigationAndReject.bind(null, to, from);
		guards.push(canceledNavigationCheck);
		return runGuardQueue(guards).then(() => {
			guards = [];
			for (const guard of beforeGuards.list()) guards.push(guardToPromiseFn(guard, to, from));
			guards.push(canceledNavigationCheck);
			return runGuardQueue(guards);
		}).then(() => {
			guards = extractComponentsGuards(updatingRecords, "beforeRouteUpdate", to, from);
			for (const record of updatingRecords) record.updateGuards.forEach((guard) => {
				guards.push(guardToPromiseFn(guard, to, from));
			});
			guards.push(canceledNavigationCheck);
			return runGuardQueue(guards);
		}).then(() => {
			guards = [];
			for (const record of enteringRecords) if (record.beforeEnter) if (isArray(record.beforeEnter)) for (const beforeEnter of record.beforeEnter) guards.push(guardToPromiseFn(beforeEnter, to, from));
			else guards.push(guardToPromiseFn(record.beforeEnter, to, from));
			guards.push(canceledNavigationCheck);
			return runGuardQueue(guards);
		}).then(() => {
			to.matched.forEach((record) => record.enterCallbacks = {});
			guards = extractComponentsGuards(enteringRecords, "beforeRouteEnter", to, from, runWithContext);
			guards.push(canceledNavigationCheck);
			return runGuardQueue(guards);
		}).then(() => {
			guards = [];
			for (const guard of beforeResolveGuards.list()) guards.push(guardToPromiseFn(guard, to, from));
			guards.push(canceledNavigationCheck);
			return runGuardQueue(guards);
		}).catch((err) => isNavigationFailure(err, ErrorTypes.NAVIGATION_CANCELLED) ? err : Promise.reject(err));
	}
	function triggerAfterEach(to, from, failure) {
		afterGuards.list().forEach((guard) => runWithContext(() => guard(to, from, failure)));
	}
	/**
	* - Cleans up any navigation guards
	* - Changes the url if necessary
	* - Calls the scrollBehavior
	*/
	function finalizeNavigation(toLocation, from, isPush, replace$1, data) {
		const error = checkCanceledNavigation(toLocation, from);
		if (error) return error;
		const isFirstNavigation = from === START_LOCATION_NORMALIZED;
		const state = !isBrowser ? {} : history.state;
		if (isPush) if (replace$1 || isFirstNavigation) routerHistory.replace(toLocation.fullPath, assign({ scroll: isFirstNavigation && state && state.scroll }, data));
		else routerHistory.push(toLocation.fullPath, data);
		currentRoute.value = toLocation;
		handleScroll(toLocation, from, isPush, isFirstNavigation);
		markAsReady();
	}
	let removeHistoryListener;
	function setupListeners() {
		if (removeHistoryListener) return;
		removeHistoryListener = routerHistory.listen((to, _from, info) => {
			if (!router.listening) return;
			const toLocation = resolve(to);
			const shouldRedirect = handleRedirectRecord(toLocation, router.currentRoute.value);
			if (shouldRedirect) {
				pushWithRedirect(assign(shouldRedirect, {
					replace: true,
					force: true
				}), toLocation).catch(noop);
				return;
			}
			pendingLocation = toLocation;
			const from = currentRoute.value;
			if (isBrowser) saveScrollPosition(getScrollKey(from.fullPath, info.delta), computeScrollPosition());
			navigate(toLocation, from).catch((error) => {
				if (isNavigationFailure(error, ErrorTypes.NAVIGATION_ABORTED | ErrorTypes.NAVIGATION_CANCELLED)) return error;
				if (isNavigationFailure(error, ErrorTypes.NAVIGATION_GUARD_REDIRECT)) {
					pushWithRedirect(assign(locationAsObject(error.to), { force: true }), toLocation).then((failure) => {
						if (isNavigationFailure(failure, ErrorTypes.NAVIGATION_ABORTED | ErrorTypes.NAVIGATION_DUPLICATED) && !info.delta && info.type === NavigationType.pop) routerHistory.go(-1, false);
					}).catch(noop);
					return Promise.reject();
				}
				if (info.delta) routerHistory.go(-info.delta, false);
				return triggerError(error, toLocation, from);
			}).then((failure) => {
				failure = failure || finalizeNavigation(toLocation, from, false);
				if (failure) {
					if (info.delta && !isNavigationFailure(failure, ErrorTypes.NAVIGATION_CANCELLED)) routerHistory.go(-info.delta, false);
					else if (info.type === NavigationType.pop && isNavigationFailure(failure, ErrorTypes.NAVIGATION_ABORTED | ErrorTypes.NAVIGATION_DUPLICATED)) routerHistory.go(-1, false);
				}
				triggerAfterEach(toLocation, from, failure);
			}).catch(noop);
		});
	}
	let readyHandlers = useCallbacks();
	let errorListeners = useCallbacks();
	let ready;
	/**
	* Trigger errorListeners added via onError and throws the error as well
	*
	* @param error - error to throw
	* @param to - location we were navigating to when the error happened
	* @param from - location we were navigating from when the error happened
	* @returns the error as a rejected promise
	*/
	function triggerError(error, to, from) {
		markAsReady(error);
		const list = errorListeners.list();
		if (list.length) list.forEach((handler) => handler(error, to, from));
		else {
			console.error(error);
		}
		return Promise.reject(error);
	}
	function isReady() {
		if (ready && currentRoute.value !== START_LOCATION_NORMALIZED) return Promise.resolve();
		return new Promise((resolve$1, reject) => {
			readyHandlers.add([resolve$1, reject]);
		});
	}
	function markAsReady(err) {
		if (!ready) {
			ready = !err;
			setupListeners();
			readyHandlers.list().forEach(([resolve$1, reject]) => err ? reject(err) : resolve$1());
			readyHandlers.reset();
		}
		return err;
	}
	function handleScroll(to, from, isPush, isFirstNavigation) {
		const { scrollBehavior } = options;
		if (!isBrowser || !scrollBehavior) return Promise.resolve();
		const scrollPosition = !isPush && getSavedScrollPosition(getScrollKey(to.fullPath, 0)) || (isFirstNavigation || !isPush) && history.state && history.state.scroll || null;
		return nextTick().then(() => scrollBehavior(to, from, scrollPosition)).then((position) => position && scrollToPosition(position)).catch((err) => triggerError(err, to, from));
	}
	const go = (delta) => routerHistory.go(delta);
	let started;
	const installedApps = /* @__PURE__ */ new Set();
	const router = {
		currentRoute,
		listening: true,
		addRoute,
		removeRoute,
		clearRoutes: matcher.clearRoutes,
		hasRoute,
		getRoutes,
		resolve,
		options,
		push,
		replace,
		go,
		back: () => go(-1),
		forward: () => go(1),
		beforeEach: beforeGuards.add,
		beforeResolve: beforeResolveGuards.add,
		afterEach: afterGuards.add,
		onError: errorListeners.add,
		isReady,
		install(app) {
			app.component("RouterLink", RouterLink);
			app.component("RouterView", RouterView);
			app.config.globalProperties.$router = router;
			Object.defineProperty(app.config.globalProperties, "$route", {
				enumerable: true,
				get: () => unref(currentRoute)
			});
			if (isBrowser && !started && currentRoute.value === START_LOCATION_NORMALIZED) {
				started = true;
				push(routerHistory.location).catch((err) => {
				});
			}
			const reactiveRoute = {};
			for (const key in START_LOCATION_NORMALIZED) Object.defineProperty(reactiveRoute, key, {
				get: () => currentRoute.value[key],
				enumerable: true
			});
			app.provide(routerKey, router);
			app.provide(routeLocationKey, shallowReactive(reactiveRoute));
			app.provide(routerViewLocationKey, currentRoute);
			const unmountApp = app.unmount;
			installedApps.add(app);
			app.unmount = function() {
				installedApps.delete(app);
				if (installedApps.size < 1) {
					pendingLocation = START_LOCATION_NORMALIZED;
					removeHistoryListener && removeHistoryListener();
					removeHistoryListener = null;
					currentRoute.value = START_LOCATION_NORMALIZED;
					started = false;
					ready = false;
				}
				unmountApp();
			};
		}
	};
	function runGuardQueue(guards) {
		return guards.reduce((promise, guard) => promise.then(() => runWithContext(guard)), Promise.resolve());
	}
	return router;
}

//#endregion
//#region src/useApi.ts
/**
* Returns the router instance. Equivalent to using `$router` inside
* templates.
*/
function useRouter() {
	return inject(routerKey);
}
/**
* Returns the current route location. Equivalent to using `$route` inside
* templates.
*/
function useRoute(_name) {
	return inject(routeLocationKey);
}

const LS_COLLAPSED = "psim_v2_sidebar_collapsed";
const LS_MODULE = "psim_v2_last_module";
const LS_RECENT_PATHS = "psim_v2_recent_paths";
const LS_OBJ_LAYOUT = "psim_v2_obj_layout";
let nextToastId = 1;
function loadJson(key, fallback) {
    try {
        const raw = localStorage.getItem(key);
        return raw ? JSON.parse(raw) : fallback;
    }
    catch {
        return fallback;
    }
}
const useUiStore = defineStore("ui", {
    state: () => ({
        sidebarCollapsed: localStorage.getItem(LS_COLLAPSED) === "1",
        activeModule: localStorage.getItem(LS_MODULE) || "tsr",
        objLayout: localStorage.getItem(LS_OBJ_LAYOUT) || "split",
        recentPaths: loadJson(LS_RECENT_PATHS, [
            {
                path: "/mnt/to_label_new/05_tlts/待送标/result/芬兰(FI)-已仿真/day_2212",
                label: "芬兰标牌数据 · day_2212",
                module: "tsr",
                country: "FI",
                ts: 0,
            },
        ]),
        toasts: [],
        serviceOk: true,
        gpu: null,
        mem: null,
        versions: {
            platform: "2.0.0",
            tsr: "1.9.0",
            obj: "1.12.2",
            gnd: "1.0.10",
        },
        versionHistory: [],
        queueDrawerOpen: false,
    }),
    actions: {
        toggleSidebar() {
            this.sidebarCollapsed = !this.sidebarCollapsed;
            try {
                localStorage.setItem(LS_COLLAPSED, this.sidebarCollapsed ? "1" : "0");
            }
            catch { }
        },
        setActiveModule(mod) {
            this.activeModule = mod;
            try {
                localStorage.setItem(LS_MODULE, mod);
            }
            catch { }
        },
        setObjLayout(layout) {
            this.objLayout = layout;
            try {
                localStorage.setItem(LS_OBJ_LAYOUT, layout);
            }
            catch { }
        },
        rememberPath(item) {
            if (!item.path.trim())
                return;
            const clean = item.path.trim();
            const filtered = this.recentPaths.filter((x) => x.path !== clean);
            this.recentPaths = [{ ...item, path: clean, ts: Date.now() }, ...filtered].slice(0, 8);
            try {
                localStorage.setItem(LS_RECENT_PATHS, JSON.stringify(this.recentPaths));
            }
            catch { }
        },
        toast(message, kind = "info", durationMs = 2800) {
            const id = nextToastId++;
            this.toasts.push({ id, message, kind });
            if (this.toasts.length > 4)
                this.toasts.shift();
            window.setTimeout(() => this.dismissToast(id), durationMs);
        },
        dismissToast(id) {
            const idx = this.toasts.findIndex((t) => t.id === id);
            if (idx >= 0)
                this.toasts.splice(idx, 1);
        },
        async copyText(text, label = "内容") {
            if (!text)
                return;
            try {
                await navigator.clipboard.writeText(text);
                this.toast(`已复制${label}`, "success", 2000);
            }
            catch {
                const ta = document.createElement("textarea");
                ta.value = text;
                ta.style.position = "fixed";
                ta.style.opacity = "0";
                document.body.appendChild(ta);
                ta.select();
                document.execCommand("copy");
                document.body.removeChild(ta);
                this.toast(`已复制${label}`, "success", 2000);
            }
        },
        async fetchSysInfo() {
            if (document.hidden)
                return;
            try {
                const r = await fetch("/api/sysinfo", { cache: "no-store" });
                if (!r.ok) {
                    this.serviceOk = false;
                    return;
                }
                const d = await r.json();
                this.serviceOk = d.ok !== false;
                if (d.gpu)
                    this.gpu = d.gpu;
                if (d.mem)
                    this.mem = d.mem;
            }
            catch {
                this.serviceOk = false;
            }
        },
        async fetchVersions() {
            try {
                const r = await fetch("/api/platform/versions", { cache: "no-store" });
                if (!r.ok)
                    return;
                const d = await r.json();
                if (d.versions) {
                    this.versions = { ...this.versions, ...d.versions };
                }
                if (Array.isArray(d.changes)) {
                    this.versionHistory = d.changes.slice(-30).reverse();
                }
            }
            catch { }
        },
    },
});
function normalizeDisplayPath(raw) {
    const s = raw.trim().replace(/^"|"$/g, "");
    if (!s)
        return { normalized: "", converted: false };
    const slash = s.replace(/\\/g, "/");
    const driveMap = {
        v: "/mnt/done_data_new",
        w: "/mnt/Data_Platform",
        z: "/mnt/Data_Platform",
    };
    if (slash.length >= 2 && slash[1] === ":") {
        const d = slash[0].toLowerCase();
        if (driveMap[d]) {
            const rest = slash.slice(2).replace(/^\/+/, "");
            return { normalized: rest ? `${driveMap[d]}/${rest}` : driveMap[d], converted: true };
        }
    }
    if (slash.startsWith("//")) {
        const parts = slash.slice(2).split("/");
        if (parts.length >= 2) {
            const share = parts[1];
            const mapShare = {
                done_data_new: "/mnt/done_data_new",
                data_platform: "/mnt/Data_Platform",
                done_data: "/mnt/done_data",
                to_label: "/mnt/to_label",
                to_label_new: "/mnt/to_label_new",
            };
            const base = mapShare[share.toLowerCase()] || `/mnt/${share}`;
            const rest = parts.slice(2).join("/");
            return { normalized: rest ? `${base}/${rest}` : base, converted: true };
        }
    }
    return { normalized: s, converted: false };
}

const COUNTRY_CN = {
    FI: "芬兰",
    CN: "中国",
    TH: "泰国",
    RU: "俄罗斯",
    DE: "德国",
    FR: "法国",
    US: "美国",
    JP: "日本",
    KR: "韩国",
    SE: "瑞典",
    NO: "挪威",
    AI: "通用区域",
};
const TRAJ_CN = {
    random: "随机多轨迹",
    follow_road: "沿自车道路",
    straight: "道路直行",
    turn: "左转轨迹",
    right: "右转轨迹",
    cross_lr: "左向右横穿",
    cross_rl: "右向左横穿",
    manual_world: "场景精细摆放",
};
const MAT_CN = {
    lane_solid_white: "白色实线",
    lane_dashed_white: "白色虚线",
    lane_solid_yellow: "黄色实线",
    lane_dashed_yellow: "黄色虚线",
};
function countryLabel(code) {
    if (!code)
        return "—";
    const up = code.trim().toUpperCase();
    return COUNTRY_CN[up] ? `${COUNTRY_CN[up]} ${up}` : up;
}
function buildDefaultTaskName(row) {
    const cc = (row.country || "").trim().toUpperCase();
    const cName = COUNTRY_CN[cc] || (cc ? `${cc} 地区` : "");
    if (row.module === "TSR") {
        if (row.dataset) {
            if (row.dataset.includes("20x50"))
                return `${cName || "芬兰"}标牌 · 20类严格配额`;
            if (row.dataset.includes("950"))
                return `${cName || "芬兰"}标牌 · 950配额生产`;
            return `${cName || "TSR"}标牌 · ${row.dataset}`;
        }
        if (row.pin_class)
            return `${cName || "TSR"}标牌 · 指定 ${row.pin_class}`;
        if (row.job?.includes("_Q"))
            return `${cName || "TSR"}标牌 · 按类配额`;
        return `${cName || "道路"}标牌 · 批量自动替换`;
    }
    if (row.module === "OBJ") {
        const traj = row.trajectory ? TRAJ_CN[row.trajectory] || row.trajectory : "";
        const clsCount = row.asset_classes?.length || 0;
        const suffix = traj || (clsCount > 1 ? `多目标(${clsCount})` : "目标障碍物仿真");
        return `${cName || "实拍道路"} · ${suffix}`;
    }
    if (row.module === "GND") {
        const mName = row.mat ? MAT_CN[row.mat] || row.mat : row.marking_mode === "replace" ? "擦除重绘" : "标线叠加";
        return `${cName || "道路标线"} · ${mName}`;
    }
    return row.job || "未命名仿真任务";
}
function moduleFeatureSummary(t) {
    if (t.module === "CLIP")
        return t.source || "Clip 自动判定";
    if (t.module === "TSR") {
        if (t.dataset)
            return `配额模板 · ${t.dataset}`;
        if (t.pin_class)
            return `指定 · ${t.pin_class}`;
        return "同形状自动匹配";
    }
    if (t.module === "OBJ") {
        const classes = t.asset_classes?.length ? Array.from(new Set(t.asset_classes)).join("/") : "3D目标";
        const traj = t.trajectory ? TRAJ_CN[t.trajectory] || t.trajectory : "默认轨迹";
        return `${classes} · ${traj}`;
    }
    if (t.module === "GND") {
        const mat = t.mat ? MAT_CN[t.mat] || t.mat : t.marking_mode === "replace" ? "擦除重绘" : "保留叠加";
        const lanes = t.lanes ? `${t.lanes}车道` : "";
        return [mat, lanes].filter(Boolean).join(" · ") || "世界系标线重绘";
    }
    return "—";
}
let fetchSeq = 0;
let detailAbort = null;
const useTasksStore = defineStore("tasks", {
    state: () => ({
        tasks: [],
        clipJobs: [],
        clipProgress: [],
        intakeJobs: [],
        deliveryJobs: [],
        taskMeta: {},
        details: {},
        detailLoading: false,
        loading: false,
        initialized: false,
        error: "",
        lastSync: 0,
    }),
    getters: {
        activeQueue(state) {
            return state.tasks
                .filter((t) => t.state === "running" || t.state === "queued")
                .sort((a, b) => {
                if (a.state !== b.state)
                    return a.state === "running" ? -1 : 1;
                return (a.created || 0) - (b.created || 0);
            });
        },
        activeCount() {
            return this.activeQueue.length;
        },
    },
    actions: {
        async fetchAll(silent = false) {
            const seq = ++fetchSeq;
            if (!silent && !this.initialized)
                this.loading = true;
            this.error = "";
            try {
                const [summaryRes, tsrRes] = await Promise.all([
                    fetch("/api/tasks/summary", { cache: "no-store" }),
                    fetch("/api/tsr/job_list", { cache: "no-store" }),
                ]);
                if (seq !== fetchSeq)
                    return;
                const summary = await summaryRes.json();
                const tsr = await tsrRes.json();
                const metaMap = summary?.task_meta || this.taskMeta || {};
                this.clipJobs = summary?.clip_jobs || [];
                this.clipProgress = summary?.clip_progress || [];
                this.intakeJobs = summary?.intake_jobs || [];
                this.deliveryJobs = summary?.delivery_jobs || [];
                this.taskMeta = metaMap;
                // Build lookup of verified completed TSR output folders so stale failed status never hides real output
                const tsrOutputMap = new Map();
                for (const j of tsr.jobs || []) {
                    if (j?.job && Number(j.n) > 0) {
                        tsrOutputMap.set(String(j.job), j);
                    }
                }
                const byJob = new Map();
                const upsert = (row) => {
                    if (!row.job)
                        return;
                    const verifiedTsr = row.module === "TSR" ? tsrOutputMap.get(row.job) : null;
                    let state = row.state || "unknown";
                    let frames = Number(row.frames) || 0;
                    let done = Number(row.done) || 0;
                    let n = Number(row.n) || 0;
                    let source = row.source || "";
                    let error = row.error || "";
                    if (verifiedTsr && (state === "failed" || n === 0)) {
                        state = "done";
                        frames = frames || Number(verifiedTsr.n) || 0;
                        done = frames;
                        n = Number(verifiedTsr.n) || n;
                        source = source || verifiedTsr.source || "";
                        error = "";
                    }
                    const custom = metaMap[row.job];
                    if (custom?.paused && (state === "running" || state === "queued")) {
                        state = "paused";
                    }
                    const existing = byJob.get(row.job);
                    const merged = {
                        ...(existing || {}),
                        ...row,
                        state,
                        frames,
                        done,
                        n,
                        source: source || existing?.source || "",
                        country: (row.country || existing?.country || (row.job.match(/^([A-Z]{2})_/)?.[1] ?? "")).toUpperCase(),
                        error,
                        customName: custom?.name || "",
                        archived: Boolean(custom?.archived),
                        displayName: "",
                    };
                    merged.displayName = merged.customName || buildDefaultTaskName(merged);
                    byJob.set(row.job, merged);
                };
                const manual = summary?.manual || {};
                const clip = summary?.clip || {};
                for (const mod of ["obj", "gnd", "tsr"]) {
                    const modUp = mod.toUpperCase();
                    for (const t of clip[mod] || []) {
                        upsert({
                            job: t.job,
                            module: String(t.module || modUp).toUpperCase(),
                            state: t.state || "unknown",
                            created: Number(t.created) || 0,
                            elapsed: t.elapsed ?? null,
                            frames: Number(t.frames) || 0,
                            done: Number(t.done) || 0,
                            n: Number(t.output_count ?? t.done ?? 0),
                            source: t.source || "",
                            country: t.country || "",
                            error: t.error || "",
                            versions: t.versions,
                            dataset: t.dataset || "",
                            pin_class: t.pin_class || "",
                            trajectory: t.trajectory || "",
                            asset_classes: t.asset_classes || [],
                            mat: t.mat || "",
                            lanes: t.lanes,
                            marking_mode: t.mode || "",
                            auto_qc_rate: t.auto_qc_rate ?? null,
                            quota_gap: t.quota_gap ?? null,
                            training_eligible: t.training_eligible ?? null,
                            parent_job: t.parent_job || "",
                        });
                    }
                    for (const r of manual[mod] || []) {
                        const p = r.params || {};
                        upsert({
                            job: r.id,
                            module: String(r.kind || modUp).toUpperCase(),
                            state: r.state || "unknown",
                            created: Number(r.t0) || 0,
                            elapsed: r.t1 && r.t0 ? Math.max(0, Number(r.t1) - Number(r.t0)) : null,
                            frames: Number(r.total) || 0,
                            done: Number(r.n) || 0,
                            n: Number(r.n) || 0,
                            source: r.source || "",
                            country: r.country || "",
                            error: r.err || "",
                            versions: r.versions,
                            trajectory: p.trajectory_mode || "",
                            asset_classes: p.cls ? [p.cls] : [],
                            mat: p.mat || "",
                            lanes: p.lanes,
                            marking_mode: p.marking_mode || "",
                        });
                    }
                }
                for (const q of summary?.quota || []) {
                    if (!q.job)
                        continue;
                    upsert({
                        job: q.job,
                        module: "TSR",
                        state: q.state || "unknown",
                        created: Number(q.created) || 0,
                        frames: Number(q.frames) || 0,
                        done: q.state === "done" ? Number(q.frames) || 0 : 0,
                        n: Number(q.output_count) || 0,
                        source: q.source || "",
                        country: q.country || "FI",
                        error: q.error || "",
                        dataset: q.dataset || "",
                        auto_qc_rate: q.auto_qc_rate ?? null,
                        quota_gap: q.quota_gap ?? null,
                        parent_job: q.parent_job || "",
                        phase: q.phase,
                        step: q.step,
                    });
                }
                for (const c of summary?.cleaning || []) {
                    if (!c.job)
                        continue;
                    upsert({
                        job: c.job,
                        module: "CLEAN",
                        state: c.state || "done",
                        created: Number(c.created) || 0,
                        frames: Number(c.frames) || 0,
                        done: Number(c.done) || 0,
                        n: Number(c.output_count) || 0,
                        scanned: Number(c.scanned) || 0,
                        source: c.source || "",
                        country: c.country || "",
                        error: c.error || "",
                        dataset: c.dataset || "",
                        customName: c.name || "",
                    });
                }
                for (const j of tsr.jobs || []) {
                    if (!j.job || byJob.has(j.job))
                        continue;
                    upsert({
                        job: j.job,
                        module: String(j.module || "TSR").toUpperCase(),
                        state: "done",
                        created: Number(j.mtime) || 0,
                        frames: Number(j.n) || 0,
                        done: Number(j.n) || 0,
                        n: Number(j.n) || 0,
                        source: j.source || j.path || "",
                        country: "",
                    });
                }
                this.tasks = Array.from(byJob.values()).sort((a, b) => (b.created || 0) - (a.created || 0));
                // Unified backend registry (CLIP/CLEAN/TSR/OBJ/GND) is authoritative for
                // non-CLIP rows; legacy-only fallback rows from task directories are kept.
                const unified = Array.isArray(summary?.unified_tasks) ? summary.unified_tasks : [];
                if (unified.length) {
                    const registryJobs = new Set(unified.map((t) => t.job));
                    const legacyOnly = this.tasks.filter((t) => !registryJobs.has(t.job));
                    const old = new Map(this.tasks.map((t) => [t.job, t]));
                    const mapped = unified.map((t) => {
                        const m = { ...(old.get(t.job) || {}), ...t };
                        m.archived = Boolean(metaMap[t.job]?.archived);
                        m.customName = metaMap[t.job]?.name || "";
                        m.displayName = m.customName || m.displayName || buildDefaultTaskName(m);
                        return m;
                    });
                    this.tasks = [...legacyOnly, ...mapped].sort((a, b) => (b.created || 0) - (a.created || 0));
                }
                // Real inventory is authoritative for output existence and counts, while
                // the task registry remains authoritative for task lifecycle and metadata.
                const outputRows = Array.isArray(summary?.outputs) ? summary.outputs : [];
                const merged = new Map(this.tasks.map(t => [t.job, { ...t, outputJob: undefined, outputFrames: undefined, outputTargets: undefined, outputSyntheticFrames: undefined, outputClasses: undefined }]));
                for (const output of outputRows) {
                    const alias = String(output.job).replace(/^(obj3d_|manual_gnd_)/, "");
                    const id = merged.has(alias) ? alias : output.job;
                    if (id !== output.job)
                        merged.delete(output.job);
                    const existing = merged.get(id);
                    const custom = metaMap[id] || metaMap[output.job];
                    const row = {
                        job: id, module: output.module, state: "done", created: Number(output.created) || 0,
                        frames: Number(output.frames) || 0, done: Number(output.frames) || 0, n: Number(output.frames) || 0,
                        source: output.source || "", dataset: output.dataset || "", displayName: "",
                        ...existing,
                        country: output.country, outputJob: output.job, outputFrames: Number(output.frames) || 0,
                        outputTargets: Number(output.targets) || 0, outputSyntheticFrames: Number(output.synthetic_frames) || 0,
                        outputClasses: output.classes || [], archived: Boolean(custom?.archived), customName: custom?.name || "",
                    };
                    row.displayName = row.customName || row.displayName || buildDefaultTaskName(row);
                    merged.set(id, row);
                }
                this.tasks = Array.from(merged.values()).sort((a, b) => (b.created || 0) - (a.created || 0));
                this.lastSync = Date.now();
                this.initialized = true;
            }
            catch (e) {
                this.error = String(e.message || e);
            }
            finally {
                this.loading = false;
            }
        },
        async fetchDetail(job, force = false) {
            if (!job)
                return null;
            if (!force && this.details[job])
                return this.details[job];
            if (detailAbort)
                detailAbort.abort();
            detailAbort = new AbortController();
            this.detailLoading = true;
            try {
                // Unified: try /api/tsr/job_detail first (supports walk_*, /data/render_hybrid/*), fallback to taskclip/render status
                let data = null;
                const primaryUrl = `/api/tsr/job_detail?job=${encodeURIComponent(job)}`;
                const r = await fetch(primaryUrl, { cache: "no-store", signal: detailAbort.signal });
                if (r.ok) {
                    data = (await r.json());
                }
                else if (/^(objtask_|gndtask_)/i.test(job)) {
                    const r2 = await fetch(`/api/taskclip/status?job=${encodeURIComponent(job)}`, {
                        cache: "no-store",
                        signal: detailAbort.signal,
                    });
                    if (r2.ok)
                        data = (await r2.json());
                }
                else if (/^(obj_|gnd_)/i.test(job)) {
                    const r2 = await fetch(`/api/render/job?id=${encodeURIComponent(job)}`, {
                        cache: "no-store",
                        signal: detailAbort.signal,
                    });
                    if (r2.ok)
                        data = (await r2.json());
                }
                if (data) {
                    this.details[job] = data;
                    return data;
                }
            }
            catch (e) {
                if (e?.name !== "AbortError") {
                    this.error = String(e);
                }
            }
            finally {
                this.detailLoading = false;
            }
            return null;
        },
        async updateTaskMeta(job, patch) {
            const r = await fetch("/api/v2/task_meta", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ job, ...patch }),
            });
            const d = await r.json();
            if (!r.ok || !d.ok)
                throw new Error(d.error || "保存失败");
            this.taskMeta[job] = d.record;
            const row = this.tasks.find((t) => t.job === job);
            if (row) {
                if (patch.name !== undefined) {
                    row.customName = d.record.name || "";
                    row.displayName = row.customName || buildDefaultTaskName(row);
                }
                if (patch.archived !== undefined) {
                    row.archived = Boolean(d.record.archived);
                }
            }
        },
        async togglePauseTask(job, pause) {
            const r = await fetch("/api/task/pause", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ job, pause }),
            });
            const d = await r.json();
            if (!r.ok || !d.ok)
                throw new Error(d.error || (pause ? "暂停失败" : "恢复失败"));
            this.taskMeta[job] = d.record;
            await this.fetchAll(true);
            return d;
        },
        async stopCleanTaskEarly(job) {
            const r = await fetch("/api/mining/pool/stop", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ pool_id: job }),
            });
            const d = await r.json();
            if (!r.ok || !d.ok)
                throw new Error(d.error || "截停失败");
            await this.fetchAll(true);
            return d;
        },
    },
});

const _hoisted_1$8 = ["width", "height"];
const _hoisted_2$8 = {
    key: 8,
    d: "M12 5v14M5 12h14"
};
const _hoisted_3$6 = {
    key: 12,
    d: "M20 6L9 17l-5-5"
};
const _hoisted_4$6 = {
    key: 13,
    d: "M18 6L6 18M6 6l12 12"
};
const _hoisted_5$6 = {
    key: 14,
    points: "6 4 20 12 6 20 6 4",
    fill: "currentColor",
    stroke: "none"
};
const _hoisted_6$6 = {
    key: 16,
    d: "M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3"
};
const _hoisted_7$5 = {
    key: 24,
    d: "M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2m3 0v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6h14"
};
const _hoisted_8$5 = {
    key: 26,
    cx: "12",
    cy: "12",
    r: "8"
};
const _sfc_main$8 = defineComponent({
    __name: 'SvgIcon',
    props: {
        name: { type: String, required: true },
        size: { type: Number, required: false }
    },
    setup(__props) {
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("svg", {
                class: "svg-icon",
                width: __props.size || 16,
                height: __props.size || 16,
                viewBox: "0 0 24 24",
                fill: "none",
                stroke: "currentColor",
                "stroke-width": "1.85",
                "stroke-linecap": "round",
                "stroke-linejoin": "round",
                "aria-hidden": "true"
            }, [
                (__props.name === 'workbench')
                    ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                        _cache[0] || (_cache[0] = createBaseVNode("rect", {
                            x: "3",
                            y: "3",
                            width: "18",
                            height: "14",
                            rx: "2"
                        }, null, -1)),
                        _cache[1] || (_cache[1] = createBaseVNode("path", { d: "M8 21h8M12 17v4M7 10l3-3 3 3 4-4" }, null, -1))
                    ], 64))
                    : (__props.name === 'tasks')
                        ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                            _cache[2] || (_cache[2] = createBaseVNode("rect", {
                                x: "3",
                                y: "4",
                                width: "18",
                                height: "16",
                                rx: "2"
                            }, null, -1)),
                            _cache[3] || (_cache[3] = createBaseVNode("path", { d: "M7 9h4M7 13h6M7 17h3M16 9l1.5 1.5L20 8" }, null, -1))
                        ], 64))
                        : (__props.name === 'delivery')
                            ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                                _cache[4] || (_cache[4] = createBaseVNode("path", { d: "M21 8v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8" }, null, -1)),
                                _cache[5] || (_cache[5] = createBaseVNode("path", { d: "M23 4H1v4h22V4zM10 12h4" }, null, -1))
                            ], 64))
                            : (__props.name === 'library')
                                ? (openBlock(), createElementBlock(Fragment, { key: 3 }, [
                                    _cache[6] || (_cache[6] = createBaseVNode("rect", {
                                        x: "3",
                                        y: "3",
                                        width: "7",
                                        height: "7",
                                        rx: "1.5"
                                    }, null, -1)),
                                    _cache[7] || (_cache[7] = createBaseVNode("rect", {
                                        x: "14",
                                        y: "3",
                                        width: "7",
                                        height: "7",
                                        rx: "1.5"
                                    }, null, -1)),
                                    _cache[8] || (_cache[8] = createBaseVNode("rect", {
                                        x: "3",
                                        y: "14",
                                        width: "7",
                                        height: "7",
                                        rx: "1.5"
                                    }, null, -1)),
                                    _cache[9] || (_cache[9] = createBaseVNode("rect", {
                                        x: "14",
                                        y: "14",
                                        width: "7",
                                        height: "7",
                                        rx: "1.5"
                                    }, null, -1))
                                ], 64))
                                : (__props.name === 'studio')
                                    ? (openBlock(), createElementBlock(Fragment, { key: 4 }, [
                                        _cache[10] || (_cache[10] = createBaseVNode("path", { d: "M12 2L2 7l10 5 10-5-10-5z" }, null, -1)),
                                        _cache[11] || (_cache[11] = createBaseVNode("path", { d: "M2 17l10 5 10-5M2 12l10 5 10-5" }, null, -1))
                                    ], 64))
                                    : (__props.name === 'settings')
                                        ? (openBlock(), createElementBlock(Fragment, { key: 5 }, [
                                            _cache[12] || (_cache[12] = createBaseVNode("circle", {
                                                cx: "12",
                                                cy: "12",
                                                r: "3"
                                            }, null, -1)),
                                            _cache[13] || (_cache[13] = createBaseVNode("path", { d: "M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.77 1.02 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" }, null, -1))
                                        ], 64))
                                        : (__props.name === 'collapse')
                                            ? (openBlock(), createElementBlock(Fragment, { key: 6 }, [
                                                _cache[14] || (_cache[14] = createBaseVNode("rect", {
                                                    x: "3",
                                                    y: "3",
                                                    width: "18",
                                                    height: "18",
                                                    rx: "2"
                                                }, null, -1)),
                                                _cache[15] || (_cache[15] = createBaseVNode("path", { d: "M9 3v18M15 9l-3 3 3 3" }, null, -1))
                                            ], 64))
                                            : (__props.name === 'expand')
                                                ? (openBlock(), createElementBlock(Fragment, { key: 7 }, [
                                                    _cache[16] || (_cache[16] = createBaseVNode("rect", {
                                                        x: "3",
                                                        y: "3",
                                                        width: "18",
                                                        height: "18",
                                                        rx: "2"
                                                    }, null, -1)),
                                                    _cache[17] || (_cache[17] = createBaseVNode("path", { d: "M9 3v18M13 9l3 3-3 3" }, null, -1))
                                                ], 64))
                                                : (__props.name === 'plus')
                                                    ? (openBlock(), createElementBlock("path", _hoisted_2$8))
                                                    : (__props.name === 'refresh')
                                                        ? (openBlock(), createElementBlock(Fragment, { key: 9 }, [
                                                            _cache[18] || (_cache[18] = createBaseVNode("path", { d: "M21 12a9 9 0 1 1-2.64-6.36L21 8" }, null, -1)),
                                                            _cache[19] || (_cache[19] = createBaseVNode("path", { d: "M21 3v5h-5" }, null, -1))
                                                        ], 64))
                                                        : (__props.name === 'search')
                                                            ? (openBlock(), createElementBlock(Fragment, { key: 10 }, [
                                                                _cache[20] || (_cache[20] = createBaseVNode("circle", {
                                                                    cx: "11",
                                                                    cy: "11",
                                                                    r: "7"
                                                                }, null, -1)),
                                                                _cache[21] || (_cache[21] = createBaseVNode("path", { d: "M21 21l-4.35-4.35" }, null, -1))
                                                            ], 64))
                                                            : (__props.name === 'copy')
                                                                ? (openBlock(), createElementBlock(Fragment, { key: 11 }, [
                                                                    _cache[22] || (_cache[22] = createBaseVNode("rect", {
                                                                        x: "9",
                                                                        y: "9",
                                                                        width: "12",
                                                                        height: "12",
                                                                        rx: "2"
                                                                    }, null, -1)),
                                                                    _cache[23] || (_cache[23] = createBaseVNode("path", { d: "M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" }, null, -1))
                                                                ], 64))
                                                                : (__props.name === 'check')
                                                                    ? (openBlock(), createElementBlock("path", _hoisted_3$6))
                                                                    : (__props.name === 'close')
                                                                        ? (openBlock(), createElementBlock("path", _hoisted_4$6))
                                                                        : (__props.name === 'play')
                                                                            ? (openBlock(), createElementBlock("polygon", _hoisted_5$6))
                                                                            : (__props.name === 'pause')
                                                                                ? (openBlock(), createElementBlock(Fragment, { key: 15 }, [
                                                                                    _cache[24] || (_cache[24] = createBaseVNode("rect", {
                                                                                        x: "6",
                                                                                        y: "4",
                                                                                        width: "4",
                                                                                        height: "16",
                                                                                        rx: "1",
                                                                                        fill: "currentColor",
                                                                                        stroke: "none"
                                                                                    }, null, -1)),
                                                                                    _cache[25] || (_cache[25] = createBaseVNode("rect", {
                                                                                        x: "14",
                                                                                        y: "4",
                                                                                        width: "4",
                                                                                        height: "16",
                                                                                        rx: "1",
                                                                                        fill: "currentColor",
                                                                                        stroke: "none"
                                                                                    }, null, -1))
                                                                                ], 64))
                                                                                : (__props.name === 'fullscreen')
                                                                                    ? (openBlock(), createElementBlock("path", _hoisted_6$6))
                                                                                    : (__props.name === 'gpu')
                                                                                        ? (openBlock(), createElementBlock(Fragment, { key: 17 }, [
                                                                                            _cache[26] || (_cache[26] = createBaseVNode("rect", {
                                                                                                x: "4",
                                                                                                y: "6",
                                                                                                width: "16",
                                                                                                height: "12",
                                                                                                rx: "2"
                                                                                            }, null, -1)),
                                                                                            _cache[27] || (_cache[27] = createBaseVNode("path", { d: "M8 10v4M12 10v4M16 10v4M2 10h2M2 14h2M20 10h2M20 14h2" }, null, -1))
                                                                                        ], 64))
                                                                                        : (__props.name === 'more')
                                                                                            ? (openBlock(), createElementBlock(Fragment, { key: 18 }, [
                                                                                                _cache[28] || (_cache[28] = createBaseVNode("circle", {
                                                                                                    cx: "5",
                                                                                                    cy: "12",
                                                                                                    r: "1.6",
                                                                                                    fill: "currentColor"
                                                                                                }, null, -1)),
                                                                                                _cache[29] || (_cache[29] = createBaseVNode("circle", {
                                                                                                    cx: "12",
                                                                                                    cy: "12",
                                                                                                    r: "1.6",
                                                                                                    fill: "currentColor"
                                                                                                }, null, -1)),
                                                                                                _cache[30] || (_cache[30] = createBaseVNode("circle", {
                                                                                                    cx: "19",
                                                                                                    cy: "12",
                                                                                                    r: "1.6",
                                                                                                    fill: "currentColor"
                                                                                                }, null, -1))
                                                                                            ], 64))
                                                                                            : (__props.name === 'alert')
                                                                                                ? (openBlock(), createElementBlock(Fragment, { key: 19 }, [
                                                                                                    _cache[31] || (_cache[31] = createBaseVNode("path", { d: "M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" }, null, -1)),
                                                                                                    _cache[32] || (_cache[32] = createBaseVNode("path", { d: "M12 9v4M12 17h.01" }, null, -1))
                                                                                                ], 64))
                                                                                                : (__props.name === 'external')
                                                                                                    ? (openBlock(), createElementBlock(Fragment, { key: 20 }, [
                                                                                                        _cache[33] || (_cache[33] = createBaseVNode("path", { d: "M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" }, null, -1)),
                                                                                                        _cache[34] || (_cache[34] = createBaseVNode("path", { d: "M15 3h6v6M10 14L21 3" }, null, -1))
                                                                                                    ], 64))
                                                                                                    : (__props.name === 'eye')
                                                                                                        ? (openBlock(), createElementBlock(Fragment, { key: 21 }, [
                                                                                                            _cache[35] || (_cache[35] = createBaseVNode("path", { d: "M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" }, null, -1)),
                                                                                                            _cache[36] || (_cache[36] = createBaseVNode("circle", {
                                                                                                                cx: "12",
                                                                                                                cy: "12",
                                                                                                                r: "3"
                                                                                                            }, null, -1))
                                                                                                        ], 64))
                                                                                                        : (__props.name === 'eye-off')
                                                                                                            ? (openBlock(), createElementBlock(Fragment, { key: 22 }, [
                                                                                                                _cache[37] || (_cache[37] = createBaseVNode("path", { d: "M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24" }, null, -1)),
                                                                                                                _cache[38] || (_cache[38] = createBaseVNode("line", {
                                                                                                                    x1: "1",
                                                                                                                    y1: "1",
                                                                                                                    x2: "23",
                                                                                                                    y2: "23"
                                                                                                                }, null, -1))
                                                                                                            ], 64))
                                                                                                            : (__props.name === 'lock')
                                                                                                                ? (openBlock(), createElementBlock(Fragment, { key: 23 }, [
                                                                                                                    _cache[39] || (_cache[39] = createBaseVNode("rect", {
                                                                                                                        x: "4",
                                                                                                                        y: "11",
                                                                                                                        width: "16",
                                                                                                                        height: "10",
                                                                                                                        rx: "2"
                                                                                                                    }, null, -1)),
                                                                                                                    _cache[40] || (_cache[40] = createBaseVNode("path", { d: "M8 11V7a4 4 0 0 1 8 0v4" }, null, -1))
                                                                                                                ], 64))
                                                                                                                : (__props.name === 'trash')
                                                                                                                    ? (openBlock(), createElementBlock("path", _hoisted_7$5))
                                                                                                                    : (__props.name === 'split')
                                                                                                                        ? (openBlock(), createElementBlock(Fragment, { key: 25 }, [
                                                                                                                            _cache[41] || (_cache[41] = createBaseVNode("rect", {
                                                                                                                                x: "3",
                                                                                                                                y: "4",
                                                                                                                                width: "18",
                                                                                                                                height: "16",
                                                                                                                                rx: "2"
                                                                                                                            }, null, -1)),
                                                                                                                            _cache[42] || (_cache[42] = createBaseVNode("path", { d: "M12 4v16M9 10l-2 2 2 2M15 10l2 2-2 2" }, null, -1))
                                                                                                                        ], 64))
                                                                                                                        : (openBlock(), createElementBlock("circle", _hoisted_8$5))
            ], 8, _hoisted_1$8));
        };
    }
});

const _hoisted_1$7 = { class: "drawer-header" };
const _hoisted_2$7 = { class: "drawer-title-wrap" };
const _hoisted_3$5 = {
    key: 0,
    class: "muted mono"
};
const _hoisted_4$5 = { class: "drawer-head-actions" };
const _hoisted_5$5 = { class: "drawer-body" };
const _hoisted_6$5 = {
    key: 0,
    class: "drawer-footer"
};
const _sfc_main$7 = defineComponent({
    __name: 'SlideDrawer',
    props: {
        open: { type: Boolean, required: true },
        title: { type: String, required: true },
        subtitle: { type: String, required: false },
        width: { type: String, required: false }
    },
    emits: ["close"],
    setup(__props, { emit: __emit }) {
        const props = __props;
        const emit = __emit;
        function onKey(ev) {
            if (ev.key === "Escape" && props.open) {
                emit("close");
            }
        }
        onMounted(() => window.addEventListener("keydown", onKey));
        onUnmounted(() => window.removeEventListener("keydown", onKey));
        return (_ctx, _cache) => {
            return (openBlock(), createBlock(Teleport, { to: "body" }, [
                createVNode(Transition, { name: "drawer-fade" }, {
                    default: withCtx(() => [
                        (__props.open)
                            ? (openBlock(), createElementBlock("div", {
                                key: 0,
                                class: "drawer-backdrop",
                                onClick: _cache[1] || (_cache[1] = withModifiers(($event) => (emit('close')), ["self"]))
                            }, [
                                createBaseVNode("aside", {
                                    class: "drawer-panel",
                                    style: normalizeStyle({ width: __props.width || '540px' })
                                }, [
                                    createBaseVNode("header", _hoisted_1$7, [
                                        createBaseVNode("div", _hoisted_2$7, [
                                            createBaseVNode("h3", null, toDisplayString(__props.title), 1),
                                            (__props.subtitle)
                                                ? (openBlock(), createElementBlock("p", _hoisted_3$5, toDisplayString(__props.subtitle), 1))
                                                : createCommentVNode("v-if", true)
                                        ]),
                                        createBaseVNode("div", _hoisted_4$5, [
                                            renderSlot(_ctx.$slots, "actions"),
                                            createBaseVNode("button", {
                                                class: "icon-btn",
                                                title: "关闭 (Esc)",
                                                onClick: _cache[0] || (_cache[0] = ($event) => (emit('close')))
                                            }, [
                                                createVNode(_sfc_main$8, {
                                                    name: "close",
                                                    size: 16
                                                })
                                            ])
                                        ])
                                    ]),
                                    createBaseVNode("div", _hoisted_5$5, [
                                        renderSlot(_ctx.$slots, "default")
                                    ]),
                                    (_ctx.$slots.footer)
                                        ? (openBlock(), createElementBlock("footer", _hoisted_6$5, [
                                            renderSlot(_ctx.$slots, "footer")
                                        ]))
                                        : createCommentVNode("v-if", true)
                                ], 4)
                            ]))
                            : createCommentVNode("v-if", true)
                    ]),
                    _: 3
                })
            ]));
        };
    }
});

const _hoisted_1$6 = {
    class: "toast-stack",
    "aria-live": "polite"
};
const _hoisted_2$6 = ["onClick"];
const _sfc_main$6 = defineComponent({
    __name: 'ToastHost',
    setup(__props) {
        const ui = useUiStore();
        return (_ctx, _cache) => {
            return (openBlock(), createBlock(Teleport, { to: "body" }, [
                createBaseVNode("div", _hoisted_1$6, [
                    createVNode(TransitionGroup, { name: "toast-slide" }, {
                        default: withCtx(() => [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(unref(ui).toasts, (t) => {
                                return (openBlock(), createElementBlock("div", {
                                    key: t.id,
                                    class: normalizeClass(["toast-item", t.kind]),
                                    onClick: ($event) => (unref(ui).dismissToast(t.id))
                                }, [
                                    createVNode(_sfc_main$8, {
                                        name: t.kind === 'error' ? 'alert' : 'check',
                                        size: 15
                                    }, null, 8, ["name"]),
                                    createBaseVNode("span", null, toDisplayString(t.message), 1)
                                ], 10, _hoisted_2$6));
                            }), 128))
                        ]),
                        _: 1
                    })
                ])
            ]));
        };
    }
});

const _hoisted_1$5 = { class: "cmdk-box" };
const _hoisted_2$5 = { class: "cmdk-input-row" };
const _hoisted_3$4 = { class: "cmdk-list" };
const _hoisted_4$4 = {
    key: 0,
    class: "empty",
    style: { "padding": "24px" }
};
const _hoisted_5$4 = ["onMouseenter", "onClick"];
const _hoisted_6$4 = { style: { "min-width": "0", "flex": "1" } };
const _hoisted_7$4 = { style: { "display": "flex", "align-items": "center", "gap": "8px" } };
const _hoisted_8$4 = { class: "truncate" };
const _hoisted_9$4 = {
    key: 0,
    class: "mono muted truncate",
    style: { "margin-top": "2px" }
};
const _hoisted_10$4 = {
    class: "muted",
    style: { "font-size": "11px" }
};
const _sfc_main$5 = defineComponent({
    __name: 'CommandPalette',
    props: {
        open: { type: Boolean, required: true }
    },
    emits: ["close"],
    setup(__props, { emit: __emit }) {
        const props = __props;
        const emit = __emit;
        const router = useRouter();
        const tasksStore = useTasksStore();
        const ui = useUiStore();
        const q = ref("");
        const activeIdx = ref(0);
        const inputEl = ref(null);
        const staticCmds = computed(() => [
            { id: "nav-wb-tsr", group: "工作台", title: "新建交通标牌仿真 (TSR)", sub: "/workbench?module=tsr", badge: "TSR", badgeClass: "tsr", run: () => { ui.setActiveModule("tsr"); router.push("/workbench?module=tsr"); } },
            { id: "nav-wb-obj", group: "工作台", title: "新建目标障碍物仿真 (OBJ)", sub: "/workbench?module=obj", badge: "OBJ", badgeClass: "obj", run: () => { ui.setActiveModule("obj"); router.push("/workbench?module=obj"); } },
            { id: "nav-wb-gnd", group: "工作台", title: "新建道路标线仿真 (GND)", sub: "/workbench?module=gnd", badge: "GND", badgeClass: "gnd", run: () => { ui.setActiveModule("gnd"); router.push("/workbench?module=gnd"); } },
            { id: "nav-tasks", group: "页面跳转", title: "任务中心", sub: "查看运行队列与全部任务", run: () => router.push("/tasks") },
            { id: "nav-delivery", group: "页面跳转", title: "任务交付", sub: "已产出任务的批量导出与交付记录", run: () => router.push("/delivery") },
            { id: "nav-library", group: "页面跳转", title: "素材库", sub: "TSR / OBJ / GND 资产检索与评级", run: () => router.push("/library") },
            { id: "nav-studio", group: "页面跳转", title: "素材工坊", sub: "素材校正与能力约束", run: () => router.push("/studio") },
            { id: "nav-settings", group: "页面跳转", title: "系统配置", sub: "节点监控与独立版本矩阵", run: () => router.push("/settings") },
            { id: "act-gpu", group: "快捷操作", title: "打开 GPU 渲染队列与显存监控", sub: "实时查看硬件负载", run: () => { ui.queueDrawerOpen = true; } },
            { id: "act-side", group: "快捷操作", title: ui.sidebarCollapsed ? "展开左侧导航栏" : "折叠左侧导航栏为图标模式", run: () => ui.toggleSidebar() },
        ]);
        const results = computed(() => {
            const kw = q.value.trim().toLowerCase();
            const matchedStatic = staticCmds.value.filter((c) => !kw || `${c.title} ${c.sub || ""} ${c.group}`.toLowerCase().includes(kw));
            const matchedTasks = tasksStore.tasks
                .filter((t) => {
                if (!kw)
                    return true;
                return `${t.displayName} ${t.job} ${t.module} ${t.country}`.toLowerCase().includes(kw);
            })
                .slice(0, kw ? 10 : 5)
                .map((t) => ({
                id: `task-${t.job}`,
                group: "直达任务结果",
                title: t.displayName,
                sub: t.job,
                badge: t.module,
                badgeClass: t.module.toLowerCase(),
                run: () => router.push(`/results/${encodeURIComponent(t.job)}`),
            }));
            return [...matchedTasks, ...matchedStatic].slice(0, 14);
        });
        watch(() => props.open, (isOpen) => {
            if (isOpen) {
                q.value = "";
                activeIdx.value = 0;
                if (!tasksStore.initialized)
                    tasksStore.fetchAll(true);
                nextTick(() => inputEl.value?.focus());
            }
        });
        watch(results, () => {
            if (activeIdx.value >= results.value.length)
                activeIdx.value = 0;
        });
        function execute(item) {
            if (!item)
                return;
            emit("close");
            item.run();
        }
        function onKey(ev) {
            if (!props.open)
                return;
            if (ev.key === "Escape") {
                ev.preventDefault();
                emit("close");
            }
            else if (ev.key === "ArrowDown") {
                ev.preventDefault();
                if (results.value.length)
                    activeIdx.value = (activeIdx.value + 1) % results.value.length;
            }
            else if (ev.key === "ArrowUp") {
                ev.preventDefault();
                if (results.value.length)
                    activeIdx.value = (activeIdx.value - 1 + results.value.length) % results.value.length;
            }
            else if (ev.key === "Enter") {
                ev.preventDefault();
                execute(results.value[activeIdx.value]);
            }
        }
        onMounted(() => window.addEventListener("keydown", onKey));
        onUnmounted(() => window.removeEventListener("keydown", onKey));
        return (_ctx, _cache) => {
            return (openBlock(), createBlock(Teleport, { to: "body" }, [
                createVNode(Transition, { name: "drawer-fade" }, {
                    default: withCtx(() => [
                        (__props.open)
                            ? (openBlock(), createElementBlock("div", {
                                key: 0,
                                class: "cmdk-backdrop",
                                onClick: _cache[1] || (_cache[1] = withModifiers(($event) => (emit('close')), ["self"]))
                            }, [
                                createBaseVNode("div", _hoisted_1$5, [
                                    createBaseVNode("div", _hoisted_2$5, [
                                        createVNode(_sfc_main$8, {
                                            name: "search",
                                            size: 16
                                        }),
                                        withDirectives(createBaseVNode("input", {
                                            ref_key: "inputEl",
                                            ref: inputEl,
                                            "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => ((q).value = $event)),
                                            placeholder: "搜索任务 ID / 名称，或输入命令快速跳转…"
                                        }, null, 512), [
                                            [vModelText, q.value]
                                        ]),
                                        _cache[2] || (_cache[2] = createBaseVNode("kbd", { class: "cmdk-kbd" }, "ESC", -1))
                                    ]),
                                    createBaseVNode("div", _hoisted_3$4, [
                                        (!results.value.length)
                                            ? (openBlock(), createElementBlock("div", _hoisted_4$4, "无匹配结果"))
                                            : createCommentVNode("v-if", true),
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(results.value, (item, idx) => {
                                            return (openBlock(), createElementBlock("button", {
                                                key: item.id,
                                                type: "button",
                                                class: normalizeClass(["cmdk-item", { active: idx === activeIdx.value }]),
                                                onMouseenter: ($event) => (activeIdx.value = idx),
                                                onClick: ($event) => (execute(item))
                                            }, [
                                                createBaseVNode("div", _hoisted_6$4, [
                                                    createBaseVNode("div", _hoisted_7$4, [
                                                        (item.badge)
                                                            ? (openBlock(), createElementBlock("span", {
                                                                key: 0,
                                                                class: normalizeClass(["badge", item.badgeClass])
                                                            }, toDisplayString(item.badge), 3))
                                                            : createCommentVNode("v-if", true),
                                                        createBaseVNode("strong", _hoisted_8$4, toDisplayString(item.title), 1)
                                                    ]),
                                                    (item.sub)
                                                        ? (openBlock(), createElementBlock("div", _hoisted_9$4, toDisplayString(item.sub), 1))
                                                        : createCommentVNode("v-if", true)
                                                ]),
                                                createBaseVNode("span", _hoisted_10$4, toDisplayString(item.group), 1)
                                            ], 42, _hoisted_5$4));
                                        }), 128))
                                    ])
                                ])
                            ]))
                            : createCommentVNode("v-if", true)
                    ]),
                    _: 1
                })
            ]));
        };
    }
});

const _hoisted_1$4 = { class: "shell" };
const _hoisted_2$4 = { class: "topbar" };
const _hoisted_3$3 = { class: "top-actions" };
const _hoisted_4$3 = {
    width: "36",
    height: "14",
    viewBox: "0 0 36 14",
    style: { "display": "block" }
};
const _hoisted_5$3 = ["points"];
const _hoisted_6$3 = { class: "mono" };
const _hoisted_7$3 = {
    key: 0,
    class: "muted mono"
};
const _hoisted_8$3 = {
    key: 1,
    class: "badge running"
};
const _hoisted_9$3 = { class: "body" };
const _hoisted_10$3 = { class: "nav-group" };
const _hoisted_11$3 = {
    key: 0,
    class: "nav-label"
};
const _hoisted_12$3 = {
    key: 1,
    class: "nav-badge"
};
const _hoisted_13$3 = { class: "nav-group" };
const _hoisted_14$2 = {
    key: 0,
    class: "nav-label"
};
const _hoisted_15$2 = { class: "side-bottom" };
const _hoisted_16$2 = { class: "side-version-bar" };
const _hoisted_17$2 = {
    key: 0,
    class: "mono"
};
const _hoisted_18$2 = ["title"];
const _hoisted_19$2 = { class: "content" };
const _hoisted_20$2 = { class: "panel" };
const _hoisted_21$3 = { class: "kv-grid" };
const _hoisted_22$3 = { class: "kv-item" };
const _hoisted_23$3 = { class: "kv-item" };
const _hoisted_24$3 = { class: "mono" };
const _hoisted_25$3 = { class: "kv-item" };
const _hoisted_26$3 = { class: "mono" };
const _hoisted_27$3 = { class: "kv-item" };
const _hoisted_28$3 = { class: "mono" };
const _hoisted_29$3 = { class: "panel" };
const _hoisted_30$3 = { class: "panel-head-row" };
const _hoisted_31$2 = {
    key: 0,
    class: "muted",
    style: { "padding": "18px 0", "text-align": "center" }
};
const _hoisted_32$2 = {
    key: 1,
    class: "obj-target-list"
};
const _hoisted_33$2 = { style: { "min-width": "0", "flex": "1" } };
const _hoisted_34$2 = { style: { "display": "flex", "align-items": "center", "gap": "6px" } };
const _hoisted_35$2 = { class: "mono muted" };
const _hoisted_36$2 = { class: "truncate" };
const _hoisted_37$2 = {
    class: "mono muted truncate",
    style: { "margin-top": "3px" }
};
const _sfc_main$4 = defineComponent({
    __name: 'App',
    setup(__props) {
        const route = useRoute();
        if (route.path === "/warehouse" && !route.query.tab && !route.query.project)
            warmWarehouse();
        const router = useRouter();
        const ui = useUiStore();
        const tasksStore = useTasksStore();
        const cmdOpen = ref(false);
        const gpuHistory = ref([0, 0, 0, 0, 0, 0, 0, 0]);
        const gpuSparkPoints = computed(() => {
            const arr = gpuHistory.value;
            if (arr.length < 2)
                return "0,12 36,12";
            return arr
                .map((v, i) => {
                const x = (i / (arr.length - 1)) * 36;
                const y = 13 - Math.max(0, Math.min(100, v)) * 0.11;
                return `${x.toFixed(1)},${y.toFixed(1)}`;
            })
                .join(" ");
        });
        function onGlobalKey(ev) {
            if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") {
                ev.preventDefault();
                cmdOpen.value = !cmdOpen.value;
            }
        }
        const primaryNav = [
            { key: "delivery", label: "数据仓库", icon: "delivery", to: "/warehouse" },
            { key: "cleaning", label: "数据清洗", icon: "filter", to: "/cleaning" },
            { key: "workbench", label: "仿真工作台", icon: "workbench", to: "/workbench" },
            { key: "tasks", label: "任务中心", icon: "tasks", to: "/tasks", badge: true },
        ];
        const assetNav = [
            { key: "library", label: "素材管理", icon: "library", to: "/library" },
        ];
        function isNavActive(to) {
            if (to === "/library" && route.path.startsWith("/studio"))
                return true;
            if (to === "/tasks" && (route.path.startsWith("/results/") || route.path.startsWith("/quality/"))) {
                return true;
            }
            return route.path.startsWith(to);
        }
        const gpuLabel = computed(() => {
            if (!ui.gpu)
                return "GPU 就绪";
            return `GPU ${Math.round(ui.gpu.utilization)}%`;
        });
        const vramLabel = computed(() => {
            if (!ui.gpu || !ui.gpu.total_mb)
                return "";
            return `${(ui.gpu.used_mb / 1024).toFixed(1)}/${(ui.gpu.total_mb / 1024).toFixed(0)}G`;
        });
        function estimateEta(t) {
            if (t.state === "queued")
                return "排队等待 GPU 锁";
            const done = Number(t.done) || 0;
            const total = Number(t.frames) || 0;
            if (done < 3 || !total || !t.created)
                return "估算中";
            const elapsedSec = Math.max(1, Date.now() / 1000 - Number(t.created));
            const perFrame = elapsedSec / done;
            const remain = Math.max(0, Math.round((total - done) * perFrame));
            if (remain < 60)
                return `预计剩余 ${remain}s`;
            return `预计剩余 ${Math.ceil(remain / 60)} 分钟`;
        }
        let sysTimer = null;
        onMounted(() => {
            window.addEventListener("keydown", onGlobalKey);
            ui.fetchSysInfo().then(() => {
                if (ui.gpu)
                    gpuHistory.value = [...gpuHistory.value.slice(-15), Math.round(ui.gpu.utilization)];
            });
            ui.fetchVersions();
            tasksStore.fetchAll(true);
            sysTimer = window.setInterval(() => {
                if (!document.hidden) {
                    ui.fetchSysInfo().then(() => {
                        if (ui.gpu)
                            gpuHistory.value = [...gpuHistory.value.slice(-15), Math.round(ui.gpu.utilization)];
                    });
                    tasksStore.fetchAll(true);
                }
            }, 15000);
        });
        onUnmounted(() => {
            window.removeEventListener("keydown", onGlobalKey);
            if (sysTimer)
                window.clearInterval(sysTimer);
        });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            const _component_router_view = resolveComponent("router-view");
            return (openBlock(), createElementBlock("div", _hoisted_1$4, [
                createBaseVNode("header", _hoisted_2$4, [
                    _cache[11] || (_cache[11] = createBaseVNode("div", { class: "brand" }, [
                        createBaseVNode("span", { class: "brand-mark" }, "◈"),
                        createBaseVNode("strong", null, "数据闭环管理平台"),
                        createBaseVNode("span", { class: "brand-sub" }, "PerceptionSim 2.0")
                    ], -1)),
                    createBaseVNode("div", _hoisted_3$3, [
                        createBaseVNode("button", {
                            type: "button",
                            class: "sys-pill",
                            title: "全局快捷搜索与跳转 (Ctrl+K)",
                            onClick: _cache[0] || (_cache[0] = ($event) => (cmdOpen.value = true))
                        }, [
                            createVNode(_sfc_main$8, {
                                name: "search",
                                size: 13
                            }),
                            _cache[8] || (_cache[8] = createBaseVNode("span", { class: "muted" }, "搜索任务 / 跳转", -1)),
                            _cache[9] || (_cache[9] = createBaseVNode("kbd", { class: "cmdk-kbd" }, "Ctrl K", -1))
                        ]),
                        createBaseVNode("button", {
                            type: "button",
                            class: "sys-pill",
                            title: "查看 GPU 资源与渲染任务队列",
                            onClick: _cache[1] || (_cache[1] = ($event) => (unref(ui).queueDrawerOpen = true))
                        }, [
                            createBaseVNode("span", {
                                class: normalizeClass(["status-dot", { offline: !unref(ui).serviceOk, busy: unref(ui).serviceOk && unref(tasksStore).activeCount > 0 }])
                            }, null, 2),
                            createBaseVNode("span", null, toDisplayString(unref(ui).serviceOk ? "服务正常" : "连接异常"), 1),
                            _cache[10] || (_cache[10] = createBaseVNode("span", { class: "muted" }, "·", -1)),
                            (openBlock(), createElementBlock("svg", _hoisted_4$3, [
                                createBaseVNode("polyline", {
                                    points: gpuSparkPoints.value,
                                    fill: "none",
                                    stroke: "#327DF5",
                                    "stroke-width": "1.6",
                                    "stroke-linecap": "round",
                                    "stroke-linejoin": "round"
                                }, null, 8, _hoisted_5$3)
                            ])),
                            createBaseVNode("span", _hoisted_6$3, toDisplayString(gpuLabel.value), 1),
                            (vramLabel.value)
                                ? (openBlock(), createElementBlock("span", _hoisted_7$3, toDisplayString(vramLabel.value), 1))
                                : createCommentVNode("v-if", true),
                            (unref(tasksStore).activeCount > 0)
                                ? (openBlock(), createElementBlock("span", _hoisted_8$3, " 队列 " + toDisplayString(unref(tasksStore).activeCount), 1))
                                : createCommentVNode("v-if", true)
                        ]),
                        createBaseVNode("button", {
                            type: "button",
                            class: "icon-btn",
                            title: "系统配置与版本信息",
                            onClick: _cache[2] || (_cache[2] = ($event) => (unref(router).push('/settings')))
                        }, [
                            createVNode(_sfc_main$8, {
                                name: "settings",
                                size: 17
                            })
                        ])
                    ])
                ]),
                createBaseVNode("div", _hoisted_9$3, [
                    createBaseVNode("aside", {
                        class: normalizeClass(["sidebar", { collapsed: unref(ui).sidebarCollapsed }])
                    }, [
                        createBaseVNode("nav", _hoisted_10$3, [
                            (openBlock(), createElementBlock(Fragment, null, renderList(primaryNav, (item) => {
                                return createVNode(_component_router_link, {
                                    onPointerenter: ($event) => (item.to === '/warehouse' && unref(warmWarehouse)()),
                                    onFocus: ($event) => (item.to === '/warehouse' && unref(warmWarehouse)()),
                                    key: item.key,
                                    to: item.to,
                                    class: normalizeClass(["nav-item", { active: isNavActive(item.to) }]),
                                    title: unref(ui).sidebarCollapsed ? item.label : undefined
                                }, {
                                    default: withCtx(() => [
                                        createVNode(_sfc_main$8, {
                                            name: item.icon,
                                            size: 17
                                        }, null, 8, ["name"]),
                                        (!unref(ui).sidebarCollapsed)
                                            ? (openBlock(), createElementBlock("span", _hoisted_11$3, toDisplayString(item.label), 1))
                                            : createCommentVNode("v-if", true),
                                        (item.badge && unref(tasksStore).activeCount > 0)
                                            ? (openBlock(), createElementBlock("span", _hoisted_12$3, toDisplayString(unref(tasksStore).activeCount), 1))
                                            : createCommentVNode("v-if", true)
                                    ]),
                                    _: 2
                                }, 1032, ["onPointerenter", "onFocus", "to", "class", "title"]);
                            }), 64))
                        ]),
                        _cache[13] || (_cache[13] = createBaseVNode("div", { class: "nav-divider" }, null, -1)),
                        createBaseVNode("nav", _hoisted_13$3, [
                            (openBlock(), createElementBlock(Fragment, null, renderList(assetNav, (item) => {
                                return createVNode(_component_router_link, {
                                    key: item.key,
                                    to: item.to,
                                    class: normalizeClass(["nav-item", { active: isNavActive(item.to) }]),
                                    title: unref(ui).sidebarCollapsed ? item.label : undefined
                                }, {
                                    default: withCtx(() => [
                                        createVNode(_sfc_main$8, {
                                            name: item.icon,
                                            size: 17
                                        }, null, 8, ["name"]),
                                        (!unref(ui).sidebarCollapsed)
                                            ? (openBlock(), createElementBlock("span", _hoisted_14$2, toDisplayString(item.label), 1))
                                            : createCommentVNode("v-if", true)
                                    ]),
                                    _: 2
                                }, 1032, ["to", "class", "title"]);
                            }), 64))
                        ]),
                        createBaseVNode("div", _hoisted_15$2, [
                            _cache[12] || (_cache[12] = createBaseVNode("div", { class: "nav-divider" }, null, -1)),
                            createBaseVNode("div", _hoisted_16$2, [
                                (!unref(ui).sidebarCollapsed)
                                    ? (openBlock(), createElementBlock("span", _hoisted_17$2, "v" + toDisplayString(unref(ui).versions.platform), 1))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("button", {
                                    type: "button",
                                    class: "icon-btn",
                                    title: unref(ui).sidebarCollapsed ? '展开导航栏' : '折叠为图标模式',
                                    onClick: _cache[3] || (_cache[3] = ($event) => (unref(ui).toggleSidebar()))
                                }, [
                                    createVNode(_sfc_main$8, {
                                        name: unref(ui).sidebarCollapsed ? 'expand' : 'collapse',
                                        size: 15
                                    }, null, 8, ["name"])
                                ], 8, _hoisted_18$2)
                            ])
                        ])
                    ], 2),
                    createBaseVNode("main", _hoisted_19$2, [
                        createVNode(_component_router_view, null, {
                            default: withCtx(({ Component }) => [
                                (openBlock(), createBlock(resolveDynamicComponent(Component)))
                            ]),
                            _: 1
                        })
                    ])
                ]),
                createCommentVNode(" GPU 资源与任务队列抽屉 (§6.5) "),
                createVNode(_sfc_main$7, {
                    open: unref(ui).queueDrawerOpen,
                    title: "GPU 渲染资源与任务队列",
                    subtitle: "基于全局调度锁 (fcntl) 串行防抢占保护",
                    width: "460px",
                    onClose: _cache[6] || (_cache[6] = ($event) => (unref(ui).queueDrawerOpen = false))
                }, {
                    default: withCtx(() => [
                        createBaseVNode("section", _hoisted_20$2, [
                            _cache[18] || (_cache[18] = createBaseVNode("h2", null, "硬件实时负载", -1)),
                            createBaseVNode("div", _hoisted_21$3, [
                                createBaseVNode("div", _hoisted_22$3, [
                                    _cache[14] || (_cache[14] = createBaseVNode("span", null, "显卡型号", -1)),
                                    createBaseVNode("b", null, toDisplayString(unref(ui).gpu?.name || "NVIDIA RTX 渲染节点"), 1)
                                ]),
                                createBaseVNode("div", _hoisted_23$3, [
                                    _cache[15] || (_cache[15] = createBaseVNode("span", null, "核心利用率 / 温度", -1)),
                                    createBaseVNode("b", _hoisted_24$3, [
                                        createTextVNode(toDisplayString(unref(ui).gpu ? `${unref(ui).gpu.utilization}%` : "—") + " ", 1),
                                        (unref(ui).gpu?.temp)
                                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                createTextVNode(" · " + toDisplayString(unref(ui).gpu.temp) + "°C", 1)
                                            ], 64))
                                            : createCommentVNode("v-if", true)
                                    ])
                                ]),
                                createBaseVNode("div", _hoisted_25$3, [
                                    _cache[16] || (_cache[16] = createBaseVNode("span", null, "显存占用", -1)),
                                    createBaseVNode("b", _hoisted_26$3, toDisplayString(unref(ui).gpu ? `${(unref(ui).gpu.used_mb / 1024).toFixed(2)} / ${(unref(ui).gpu.total_mb / 1024).toFixed(1)} GB` : "—"), 1)
                                ]),
                                createBaseVNode("div", _hoisted_27$3, [
                                    _cache[17] || (_cache[17] = createBaseVNode("span", null, "系统可用内存", -1)),
                                    createBaseVNode("b", _hoisted_28$3, toDisplayString(unref(ui).mem?.total_mb ? `${((unref(ui).mem.avail_mb || 0) / 1024).toFixed(1)} / ${(unref(ui).mem.total_mb / 1024).toFixed(0)} GB` : "正常"), 1)
                                ])
                            ])
                        ]),
                        createBaseVNode("section", _hoisted_29$3, [
                            createBaseVNode("div", _hoisted_30$3, [
                                createBaseVNode("h2", null, "当前队列 (" + toDisplayString(unref(tasksStore).activeCount) + ")", 1),
                                createBaseVNode("button", {
                                    type: "button",
                                    class: "link-btn",
                                    onClick: _cache[4] || (_cache[4] = ($event) => (unref(tasksStore).fetchAll()))
                                }, "刷新队列")
                            ]),
                            (!unref(tasksStore).activeQueue.length)
                                ? (openBlock(), createElementBlock("div", _hoisted_31$2, " 当前 GPU 空闲，无运行中或排队任务，可随时提交新仿真。 "))
                                : (openBlock(), createElementBlock("div", _hoisted_32$2, [
                                    (openBlock(true), createElementBlock(Fragment, null, renderList(unref(tasksStore).activeQueue, (qt, idx) => {
                                        return (openBlock(), createElementBlock("div", {
                                            key: qt.job,
                                            class: "obj-target-item",
                                            onClick: _cache[5] || (_cache[5] = ($event) => { unref(ui).queueDrawerOpen = false; unref(router).push('/tasks'); })
                                        }, [
                                            createBaseVNode("div", _hoisted_33$2, [
                                                createBaseVNode("div", _hoisted_34$2, [
                                                    createBaseVNode("span", _hoisted_35$2, toDisplayString(String(idx + 1).padStart(2, "0")), 1),
                                                    createBaseVNode("span", {
                                                        class: normalizeClass(["badge", qt.module.toLowerCase()])
                                                    }, toDisplayString(qt.module), 3),
                                                    createBaseVNode("strong", _hoisted_36$2, toDisplayString(qt.displayName), 1)
                                                ]),
                                                createBaseVNode("div", _hoisted_37$2, toDisplayString(qt.job) + " · " + toDisplayString(qt.done) + "/" + toDisplayString(qt.frames || "—") + " · " + toDisplayString(estimateEta(qt)), 1)
                                            ]),
                                            createBaseVNode("span", {
                                                class: normalizeClass(["badge", qt.state])
                                            }, toDisplayString(qt.state === "running" ? "运行中" : "排队中"), 3)
                                        ]));
                                    }), 128))
                                ]))
                        ])
                    ]),
                    _: 1
                }, 8, ["open"]),
                createVNode(_sfc_main$5, {
                    open: cmdOpen.value,
                    onClose: _cache[7] || (_cache[7] = ($event) => (cmdOpen.value = false))
                }, null, 8, ["open"]),
                createVNode(_sfc_main$6)
            ]));
        };
    }
});

const OBJ_GROUP_CN = {
    "CANON/car": "家用轿车 · 机动车",
    "CANON/suv": "SUV / 越野车",
    "CANON/van": "厢式货车 / 面包车",
    "CANON/truck": "重型卡车 / 货车",
    "CANON/bus": "公交 / 大巴车",
    "CANON/pickup": "皮卡车",
    "CANON/motorcycle": "摩托车",
    "CANON/bicycle": "自行车",
    "CANON/cyclist": "骑行者",
    "CANON/tricycle": "三轮车",
    "CANON/pedestrian": "行人",
    "CANON/forklift": "叉车 · 工程车",
    "CANON/wheelbarrow": "手推车",
    "OBS/cone": "交通锥桶",
    "OBS/traffic_cone": "交通锥桶",
    "OBS/barrier": "道路护栏 / 水马",
    "OBS/water_barrier": "水马护栏",
    "OBS/bollard": "防撞立柱",
    "OBS/drum": "防撞桶",
    "OBS/warning_triangle": "三角警示牌",
    "OBS/tire": "散落轮胎",
    "OBS/box": "散落纸箱 / 杂物",
};
const GND_KEY_CN = {
    lane_solid_white: { label: "白色单实线", color: "白色", pattern: "实线", supported: true },
    lane_dashed_white: { label: "白色单虚线", color: "白色", pattern: "虚线", supported: true },
    lane_solid_yellow: { label: "黄色单实线", color: "黄色", pattern: "实线", supported: true },
    lane_dashed_yellow: { label: "黄色单虚线", color: "黄色", pattern: "虚线", supported: true },
    lane_double_yellow: { label: "双黄实线", color: "黄色", pattern: "双实线", supported: false },
    lane_double_white: { label: "双白实线", color: "白色", pattern: "双实线", supported: false },
    stop_line_white: { label: "白色停止线", color: "白色", pattern: "停止线", supported: false },
    crosswalk_white: { label: "人行横道斑马线", color: "白色", pattern: "斑马线", supported: false },
};
function readableObjGroup(key) {
    if (OBJ_GROUP_CN[key])
        return OBJ_GROUP_CN[key];
    const clean = key.replace(/^(CANON|OBS)\//, "");
    return OBJ_GROUP_CN[`CANON/${clean}`] || OBJ_GROUP_CN[`OBS/${clean}`] || clean;
}
function readableTsrCategory(cls) {
    const s = cls.toLowerCase();
    if (s.includes("speed_limit") || s.includes("end_of_speed"))
        return "限速标牌";
    if (s.includes("prohibition") || s.includes("no_") || s.includes("stop"))
        return "禁令标牌";
    if (s.includes("warning") || s.includes("caution") || s.includes("danger") || s.includes("pedestrian"))
        return "警告标牌";
    if (s.includes("mandatory") || s.includes("turn") || s.includes("ahead") || s.includes("direction"))
        return "指示标牌";
    return "通用标牌";
}
let metaAbort = null;
const useAssetsStore = defineStore("assets", {
    state: () => ({
        tsrCountries: [],
        tsrTotalAssets: 0,
        tsrLoadedAt: 0,
        tsrLoading: false,
        tsrMetaByCountry: {},
        tsrMetaLoading: false,
        objGroups: [],
        objFlatAssets: [],
        objLoaded: false,
        objLoading: false,
        gndAssets: [],
        gndLoaded: false,
        gndLoading: false,
        quotaTemplates: [],
        quotaLoaded: false,
        error: "",
    }),
    actions: {
        async ensureTsrLibrary(force = false) {
            if (!force && this.tsrCountries.length && Date.now() - this.tsrLoadedAt < 300000) {
                return this.tsrCountries;
            }
            if (this.tsrLoading)
                return this.tsrCountries;
            this.tsrLoading = true;
            this.error = "";
            try {
                const r = await fetch("/api/tsr/library");
                if (!r.ok)
                    throw new Error(`TSR 素材库读取失败 (${r.status})`);
                const d = await r.json();
                this.tsrCountries = d.countries || [];
                this.tsrTotalAssets = d.total_assets || this.tsrCountries.reduce((s, c) => s + (c.count || 0), 0);
                this.tsrLoadedAt = Date.now();
            }
            catch (e) {
                this.error = String(e.message || e);
            }
            finally {
                this.tsrLoading = false;
            }
            return this.tsrCountries;
        },
        async loadTsrCountryMeta(country, force = false) {
            const cc = country.trim().toUpperCase();
            if (!cc)
                return [];
            if (!force && this.tsrMetaByCountry[cc])
                return this.tsrMetaByCountry[cc];
            if (metaAbort)
                metaAbort.abort();
            metaAbort = new AbortController();
            this.tsrMetaLoading = true;
            try {
                const r = await fetch(`/api/tsr/library_meta?country=${encodeURIComponent(cc)}`, {
                    signal: metaAbort.signal,
                });
                if (r.ok) {
                    const d = await r.json();
                    const list = (d.classes || []);
                    this.tsrMetaByCountry[cc] = list;
                    return list;
                }
            }
            catch (e) {
                if (e?.name === "AbortError")
                    return [];
            }
            finally {
                this.tsrMetaLoading = false;
            }
            return [];
        },
        async ensureQuotaTemplates(force = false) {
            if (!force && this.quotaLoaded && this.quotaTemplates.length)
                return this.quotaTemplates;
            try {
                const r = await fetch("/api/tsr/quota_templates", { cache: "no-store" });
                if (r.ok) {
                    const d = await r.json();
                    this.quotaTemplates = d.templates || [];
                    this.quotaLoaded = true;
                }
            }
            catch { }
            return this.quotaTemplates;
        },
        async ensureObjAssets(force = false) {
            if (!force && this.objLoaded)
                return this.objGroups;
            if (this.objLoading)
                return this.objGroups;
            this.objLoading = true;
            try {
                const [groupRes, flatRes, lcRes] = await Promise.all([
                    fetch("/api/assets/list?module=obj"),
                    fetch("/api/taskclip/assets").catch(() => null),
                    fetch("/api/assets/lifecycle?module=obj").catch(() => null),
                ]);
                const lcRecords = lcRes && lcRes.ok ? ((await lcRes.json()).records || {}) : {};
                if (groupRes.ok) {
                    const d = await groupRes.json();
                    const groups = (d.assets?.obj || []);
                    for (const g of groups) {
                        if (!g.assets && Array.isArray(g.files)) {
                            const cls = g.key.replace(/^OBS\//, "");
                            g.assets = g.files.map((fn) => ({
                                uid: fn.replace(/\.glb$/i, ""),
                                class: cls,
                                display_name: `${readableObjGroup(g.key)} · ${fn.replace(/\.glb$/i, "")}`,
                                motion_group: g.motion_group,
                                fixed_pose: true,
                                lifecycle: lcRecords[`obj:${fn.replace(/\.glb$/i, "")}`]?.lifecycle || "unrated",
                            }));
                        }
                        else if (g.assets) {
                            for (const a of g.assets) {
                                a.class = a.class || g.key.replace(/^(CANON|OBS)\//, "");
                                a.lifecycle = lcRecords[`obj:${a.uid}`]?.lifecycle || "unrated";
                            }
                        }
                    }
                    this.objGroups = groups;
                }
                if (flatRes && flatRes.ok) {
                    const fd = await flatRes.json();
                    this.objFlatAssets = (fd.assets || []).map((a) => ({
                        ...a,
                        lifecycle: lcRecords[`obj:${a.uid}`]?.lifecycle || "unrated",
                    }));
                }
                else {
                    this.objFlatAssets = this.objGroups.flatMap((g) => g.assets || []);
                }
                this.objLoaded = true;
            }
            catch (e) {
                this.error = String(e.message || e);
            }
            finally {
                this.objLoading = false;
            }
            return this.objGroups;
        },
        async ensureGndAssets(force = false) {
            if (!force && this.gndLoaded)
                return this.gndAssets;
            if (this.gndLoading)
                return this.gndAssets;
            this.gndLoading = true;
            try {
                const r = await fetch("/api/gnd/assets");
                if (r.ok) {
                    const d = await r.json();
                    const raw = (d.assets || []);
                    this.gndAssets = raw.map((a) => {
                        const preset = GND_KEY_CN[a.key];
                        return {
                            key: a.key,
                            name: a.name || a.key,
                            label_zh: preset?.label || a.label_zh || a.name || a.key,
                            color: preset?.color || a.color || (String(a.key).includes("yellow") ? "黄色" : "白色"),
                            pattern: preset?.pattern || (String(a.key).includes("dash") ? "虚线" : "实线"),
                            thumb: a.thumb || `/api/gnd/asset_thumb?key=${encodeURIComponent(a.key)}&wear=0`,
                            supported_clip: preset ? preset.supported : ["lane_solid_white", "lane_solid_yellow", "lane_dashed_white", "lane_dashed_yellow"].includes(a.key),
                        };
                    });
                }
                if (!this.gndAssets.length) {
                    this.gndAssets = Object.entries(GND_KEY_CN).slice(0, 4).map(([key, info]) => ({
                        key,
                        name: key,
                        label_zh: info.label,
                        color: info.color,
                        pattern: info.pattern,
                        thumb: `/api/gnd/asset_thumb?key=${encodeURIComponent(key)}&wear=0`,
                        supported_clip: info.supported,
                    }));
                }
                this.gndLoaded = true;
            }
            catch (e) {
                this.error = String(e.message || e);
            }
            finally {
                this.gndLoading = false;
            }
            return this.gndAssets;
        },
    },
});

const _hoisted_1$3 = { class: "panel ds-card" };
const _hoisted_2$3 = { class: "panel-head-row" };
const _hoisted_3$2 = { class: "seg-mini" };
const _hoisted_4$2 = { class: "path-row" };
const _hoisted_5$2 = ["value", "placeholder", "onKeydown"];
const _hoisted_6$2 = ["disabled"];
const _hoisted_7$2 = {
    key: 0,
    class: "path-convert-hint"
};
const _hoisted_8$2 = {
    key: 1,
    class: "recent-paths"
};
const _hoisted_9$2 = ["title", "onClick"];
const _hoisted_10$2 = {
    key: 1,
    class: "history-picker"
};
const _hoisted_11$2 = {
    key: 0,
    class: "muted",
    style: { "padding": "12px 0" }
};
const _hoisted_12$2 = ["onClick"];
const _hoisted_13$2 = { class: "hp-top" };
const _hoisted_14$1 = { class: "badge neutral" };
const _hoisted_15$1 = { class: "mono muted truncate" };
const _hoisted_16$1 = {
    key: 2,
    class: "alert-box danger",
    style: { "margin-top": "10px" }
};
const _hoisted_17$1 = {
    key: 3,
    class: "check-card"
};
const _hoisted_18$1 = { class: "check-head" };
const _hoisted_19$1 = { class: "check-ok" };
const _hoisted_20$1 = { class: "mono muted" };
const _hoisted_21$2 = { class: "check-metrics" };
const _hoisted_22$2 = { key: 0 };
const _hoisted_23$2 = { class: "mono" };
const _hoisted_24$2 = { key: 1 };
const _hoisted_25$2 = { class: "mono" };
const _hoisted_26$2 = ["title"];
const _hoisted_27$2 = { class: "country-inline-row" };
const _hoisted_28$2 = { class: "country-quick" };
const _hoisted_29$2 = ["value"];
const _hoisted_30$2 = ["onClick"];
const _sfc_main$3 = defineComponent({
    __name: 'DataSourceCard',
    props: {
        module: { type: String, required: true },
        modelValue: { type: String, required: true },
        country: { type: String, required: true }
    },
    emits: ["update:modelValue", "update:country", "checked"],
    setup(__props, { expose: __expose, emit: __emit }) {
        const props = __props;
        const emit = __emit;
        const ui = useUiStore();
        const tasksStore = useTasksStore();
        const sourceTab = ref("server");
        const checking = ref(false);
        const checkError = ref("");
        const checkResult = ref(null);
        const checkCache = new Map();
        const pathConversion = computed(() => normalizeDisplayPath(props.modelValue));
        const recentForModule = computed(() => ui.recentPaths.filter((p) => p.module === props.module || props.module === "tsr").slice(0, 4));
        const historyPaths = computed(() => {
            const modUp = props.module.toUpperCase();
            const seen = new Set();
            const list = [];
            for (const t of tasksStore.tasks) {
                if (t.module !== modUp || !t.source || seen.has(t.source))
                    continue;
                if (t.source.startsWith("/data/render"))
                    continue;
                seen.add(t.source);
                list.push({
                    path: t.source,
                    job: t.job,
                    label: t.displayName,
                    country: t.country,
                    frames: t.frames || t.n || 0,
                });
                if (list.length >= 12)
                    break;
            }
            return list;
        });
        watch(() => [props.modelValue, props.module], () => {
            const key = `${props.module}:${props.modelValue.trim()}`;
            const cached = checkCache.get(key) || null;
            checkResult.value = cached;
            checkError.value = "";
            emit("checked", cached);
        });
        function pickPath(p, cc) {
            emit("update:modelValue", p);
            if (cc)
                emit("update:country", cc);
            sourceTab.value = "server";
        }
        function applyConvertedPath() {
            if (pathConversion.value.converted) {
                emit("update:modelValue", pathConversion.value.normalized);
            }
        }
        async function runCheck() {
            const raw = props.modelValue.trim();
            if (!raw) {
                checkError.value = "请输入服务器挂载目录或 Windows 网络共享路径";
                return;
            }
            const key = `${props.module}:${raw}`;
            checking.value = true;
            checkError.value = "";
            try {
                let data;
                if (props.module === "tsr") {
                    const r = await fetch(`/api/tsr/path_info?path=${encodeURIComponent(raw)}`, { cache: "no-store" });
                    data = await r.json();
                    if (!r.ok || !data.ok)
                        throw new Error(data.error || `HTTP ${r.status}`);
                }
                else {
                    const r = await fetch("/api/taskclip/inspect", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ path: raw, module: props.module }),
                    });
                    data = await r.json();
                    if (!r.ok || !data.ok)
                        throw new Error(data.error || `HTTP ${r.status}`);
                }
                checkResult.value = data;
                checkCache.set(key, data);
                if (data.country) {
                    emit("update:country", String(data.country).toUpperCase());
                }
                ui.rememberPath({
                    path: data.path || raw,
                    label: `${data.dir_name || (data.path || raw).split("/").pop() || "数据集"}`,
                    module: props.module,
                    country: data.country || props.country,
                    frames: data.images ?? data.frames,
                });
                emit("checked", data);
            }
            catch (e) {
                checkResult.value = null;
                checkError.value = String(e.message || e);
                emit("checked", null);
            }
            finally {
                checking.value = false;
            }
        }
        __expose({ runCheck });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("section", _hoisted_1$3, [
                createBaseVNode("div", _hoisted_2$3, [
                    _cache[4] || (_cache[4] = createBaseVNode("h2", null, "① 数据来源", -1)),
                    createBaseVNode("div", _hoisted_3$2, [
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: sourceTab.value === 'server' }),
                            onClick: _cache[0] || (_cache[0] = ($event) => (sourceTab.value = 'server'))
                        }, " 服务器目录 ", 2),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: sourceTab.value === 'history' }),
                            onClick: _cache[1] || (_cache[1] = ($event) => { sourceTab.value = 'history'; if (!unref(tasksStore).initialized)
                                unref(tasksStore).fetchAll(true); })
                        }, " 历史任务复用 ", 2)
                    ])
                ]),
                (sourceTab.value === 'server')
                    ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                        _cache[7] || (_cache[7] = createBaseVNode("label", { class: "field-label" }, "数据路径", -1)),
                        createBaseVNode("div", _hoisted_4$2, [
                            createBaseVNode("input", {
                                value: __props.modelValue,
                                placeholder: __props.module === 'tsr'
                                    ? '例如 /mnt/to_label_new/05_tlts/待送标/result/芬兰(FI)-已仿真/day_2212'
                                    : '例如 /mnt/done_data_new/18_bev-obj/02_overseas/RU/03_comp/...',
                                onInput: _cache[2] || (_cache[2] = ($event) => (emit('update:modelValue', $event.target.value))),
                                onKeydown: withKeys(withModifiers(runCheck, ["prevent"]), ["enter"])
                            }, null, 40, _hoisted_5$2),
                            createBaseVNode("button", {
                                type: "button",
                                class: "btn secondary",
                                disabled: checking.value,
                                onClick: runCheck
                            }, [
                                createVNode(_sfc_main$8, {
                                    name: "search",
                                    size: 14
                                }),
                                createBaseVNode("span", null, toDisplayString(checking.value ? "扫描中…" : "检查数据"), 1)
                            ], 8, _hoisted_6$2)
                        ]),
                        (pathConversion.value.converted)
                            ? (openBlock(), createElementBlock("div", _hoisted_7$2, [
                                createBaseVNode("span", null, [
                                    _cache[5] || (_cache[5] = createTextVNode("已识别 Windows 共享路径 → ", -1)),
                                    createBaseVNode("code", null, toDisplayString(pathConversion.value.normalized), 1)
                                ]),
                                createBaseVNode("button", {
                                    type: "button",
                                    class: "link-btn",
                                    onClick: applyConvertedPath
                                }, "替换为挂载路径")
                            ]))
                            : createCommentVNode("v-if", true),
                        (recentForModule.value.length)
                            ? (openBlock(), createElementBlock("div", _hoisted_8$2, [
                                _cache[6] || (_cache[6] = createBaseVNode("span", { class: "muted" }, "最近使用：", -1)),
                                (openBlock(true), createElementBlock(Fragment, null, renderList(recentForModule.value, (rp) => {
                                    return (openBlock(), createElementBlock("button", {
                                        key: rp.path,
                                        type: "button",
                                        class: "chip-btn",
                                        title: rp.path,
                                        onClick: ($event) => (pickPath(rp.path, rp.country))
                                    }, [
                                        createTextVNode(toDisplayString(rp.label), 1),
                                        (rp.frames)
                                            ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                createTextVNode(" · " + toDisplayString(rp.frames), 1)
                                            ], 64))
                                            : createCommentVNode("v-if", true)
                                    ], 8, _hoisted_9$2));
                                }), 128))
                            ]))
                            : createCommentVNode("v-if", true)
                    ], 64))
                    : (openBlock(), createElementBlock("div", _hoisted_10$2, [
                        (!historyPaths.value.length)
                            ? (openBlock(), createElementBlock("div", _hoisted_11$2, " 暂无可复用的历史 " + toDisplayString(__props.module.toUpperCase()) + " 数据路径，请直接输入服务器目录。 ", 1))
                            : createCommentVNode("v-if", true),
                        (openBlock(true), createElementBlock(Fragment, null, renderList(historyPaths.value, (hp) => {
                            return (openBlock(), createElementBlock("button", {
                                key: hp.path,
                                type: "button",
                                class: "history-path-item",
                                onClick: ($event) => (pickPath(hp.path, hp.country))
                            }, [
                                createBaseVNode("div", _hoisted_13$2, [
                                    createBaseVNode("strong", null, toDisplayString(hp.label), 1),
                                    createBaseVNode("span", _hoisted_14$1, toDisplayString(hp.country || "—") + " · " + toDisplayString(hp.frames) + " 帧", 1)
                                ]),
                                createBaseVNode("div", _hoisted_15$1, toDisplayString(hp.path), 1)
                            ], 8, _hoisted_12$2));
                        }), 128))
                    ])),
                (checkError.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_16$1, [
                        createVNode(_sfc_main$8, {
                            name: "alert",
                            size: 15
                        }),
                        createBaseVNode("span", null, toDisplayString(checkError.value), 1)
                    ]))
                    : createCommentVNode("v-if", true),
                (checkResult.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_17$1, [
                        createBaseVNode("div", _hoisted_18$1, [
                            createBaseVNode("span", _hoisted_19$1, [
                                createVNode(_sfc_main$8, {
                                    name: "check",
                                    size: 15
                                }),
                                _cache[8] || (_cache[8] = createTextVNode(" 数据检查通过", -1))
                            ]),
                            createBaseVNode("span", _hoisted_20$1, toDisplayString(checkResult.value.dir_name || checkResult.value.camera || "已就绪"), 1)
                        ]),
                        createBaseVNode("div", _hoisted_21$2, [
                            createBaseVNode("div", null, [
                                createBaseVNode("span", null, toDisplayString(__props.module === "tsr" ? "原始图片" : "有效序列帧"), 1),
                                createBaseVNode("b", null, toDisplayString((checkResult.value.images ?? checkResult.value.frames ?? 0).toLocaleString()) + " 张", 1)
                            ]),
                            createBaseVNode("div", null, [
                                _cache[9] || (_cache[9] = createBaseVNode("span", null, "国家 / 地区", -1)),
                                createBaseVNode("b", null, toDisplayString(checkResult.value.country || __props.country || "手动指定"), 1)
                            ]),
                            (checkResult.value.camera)
                                ? (openBlock(), createElementBlock("div", _hoisted_22$2, [
                                    _cache[10] || (_cache[10] = createBaseVNode("span", null, "前向相机", -1)),
                                    createBaseVNode("b", _hoisted_23$2, toDisplayString(checkResult.value.camera), 1)
                                ]))
                                : createCommentVNode("v-if", true),
                            (checkResult.value.calibration)
                                ? (openBlock(), createElementBlock("div", _hoisted_24$2, [
                                    _cache[11] || (_cache[11] = createBaseVNode("span", null, "标定 / 点云同步", -1)),
                                    createBaseVNode("b", _hoisted_25$2, toDisplayString(checkResult.value.max_time_offset_ms) + " ms", 1)
                                ]))
                                : createCommentVNode("v-if", true)
                        ]),
                        createBaseVNode("div", {
                            class: "mono muted truncate",
                            style: { "margin-top": "6px" },
                            title: checkResult.value.path
                        }, " 解析路径：" + toDisplayString(checkResult.value.path), 9, _hoisted_26$2)
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", _hoisted_27$2, [
                    _cache[12] || (_cache[12] = createBaseVNode("label", {
                        class: "field-label",
                        style: { "margin": "0" }
                    }, "国家 / 地区", -1)),
                    createBaseVNode("div", _hoisted_28$2, [
                        createBaseVNode("input", {
                            class: "small-input mono",
                            maxlength: "2",
                            value: __props.country,
                            placeholder: "FI",
                            onInput: _cache[3] || (_cache[3] = ($event) => (emit('update:country', $event.target.value.toUpperCase())))
                        }, null, 40, _hoisted_29$2),
                        (openBlock(), createElementBlock(Fragment, null, renderList(['FI', 'CN', 'TH', 'RU', 'DE'], (cc) => {
                            return createBaseVNode("button", {
                                key: cc,
                                type: "button",
                                class: normalizeClass(["chip-btn", { active: __props.country.toUpperCase() === cc }]),
                                onClick: ($event) => (emit('update:country', cc))
                            }, toDisplayString(cc), 11, _hoisted_30$2);
                        }), 64))
                    ])
                ])
            ]));
        };
    }
});

const _hoisted_1$2 = ["src", "alt"];
const _hoisted_2$2 = ["title"];
const _sfc_main$2 = defineComponent({
    __name: 'SafeThumb',
    props: {
        src: { type: String, required: true },
        alt: { type: String, required: false },
        label: { type: String, required: false },
        fit: { type: String, required: false }
    },
    setup(__props) {
        const props = __props;
        const failed = ref(false);
        const loaded = ref(false);
        watch(() => props.src, () => {
            failed.value = false;
            loaded.value = false;
        });
        return (_ctx, _cache) => {
            return (openBlock(), createElementBlock("div", {
                class: normalizeClass(["safe-thumb", { loaded: loaded.value }])
            }, [
                (!failed.value && __props.src)
                    ? (openBlock(), createElementBlock("img", {
                        key: 0,
                        src: __props.src,
                        alt: __props.alt || __props.label || '',
                        loading: "lazy",
                        decoding: "async",
                        style: normalizeStyle({ objectFit: __props.fit || 'contain' }),
                        onLoad: _cache[0] || (_cache[0] = ($event) => (loaded.value = true)),
                        onError: _cache[1] || (_cache[1] = ($event) => (failed.value = true))
                    }, null, 44, _hoisted_1$2))
                    : (openBlock(), createElementBlock("div", {
                        key: 1,
                        class: "safe-thumb-fallback",
                        title: __props.label || __props.alt || '暂无预览'
                    }, [
                        createBaseVNode("span", null, toDisplayString((__props.label || __props.alt || "ASSET").slice(0, 10)), 1)
                    ], 8, _hoisted_2$2))
            ], 2));
        };
    }
});

const _hoisted_1$1 = { class: "page" };
const _hoisted_2$1 = { class: "page-head" };
const _hoisted_3$1 = { class: "head-actions" };
const _hoisted_4$1 = { class: "tabs" };
const _hoisted_5$1 = { class: "head-actions" };
const _hoisted_6$1 = { class: "tabs" };
const _hoisted_7$1 = { class: "module-bar" };
const _hoisted_8$1 = { class: "tabs" };
const _hoisted_9$1 = { style: { "display": "flex", "align-items": "center", "gap": "8px" } };
const _hoisted_10$1 = {
    key: 0,
    class: "alert-box warn",
    style: { "justify-content": "space-between", "flex-wrap": "wrap" }
};
const _hoisted_11$1 = { style: { "display": "flex", "align-items": "center", "gap": "8px", "flex-wrap": "wrap" } };
const _hoisted_12$1 = { class: "mono" };
const _hoisted_13$1 = { class: "seg-mini" };
const _hoisted_14 = { class: "wb-main" };
const _hoisted_15 = {
    key: 0,
    class: "alert-box info"
};
const _hoisted_16 = { class: "panel" };
const _hoisted_17 = { class: "panel-head-row" };
const _hoisted_18 = { class: "muted" };
const _hoisted_19 = { class: "strategy-cards" };
const _hoisted_20 = {
    key: 0,
    style: { "margin-top": "14px", "padding-top": "14px", "border-top": "1px solid var(--border-subtle)" }
};
const _hoisted_21$1 = { style: { "display": "flex", "gap": "12px", "align-items": "end", "flex-wrap": "wrap" } };
const _hoisted_22$1 = {
    class: "quota-thumb-box",
    style: { "width": "96px", "height": "60px" }
};
const _hoisted_23$1 = {
    key: 1,
    class: "safe-thumb-fallback"
};
const _hoisted_24$1 = {
    class: "muted",
    style: { "font-size": "12px", "padding-bottom": "6px" }
};
const _hoisted_25$1 = { class: "mono" };
const _hoisted_26$1 = {
    class: "asset-picker-grid",
    style: { "margin-top": "10px" }
};
const _hoisted_27$1 = ["title", "onClick"];
const _hoisted_28$1 = { class: "asset-pick-thumb" };
const _hoisted_29$1 = { class: "truncate" };
const _hoisted_30$1 = {
    key: 0,
    class: "muted",
    style: { "padding": "12px" }
};
const _hoisted_31$1 = {
    key: 1,
    style: { "margin-top": "14px", "padding-top": "14px", "border-top": "1px solid var(--border-subtle)" }
};
const _hoisted_32$1 = { style: { "display": "flex", "gap": "10px", "flex-wrap": "wrap", "align-items": "end" } };
const _hoisted_33$1 = { style: { "flex": "1", "min-width": "220px" } };
const _hoisted_34$1 = ["value"];
const _hoisted_35$1 = { style: { "display": "flex", "gap": "6px" } };
const _hoisted_36$1 = ["disabled"];
const _hoisted_37$1 = { class: "quota-toolbar" };
const _hoisted_38$1 = { style: { "display": "flex", "gap": "6px", "align-items": "center", "flex-wrap": "wrap" } };
const _hoisted_39$1 = { style: { "display": "flex", "gap": "8px", "align-items": "center" } };
const _hoisted_40$1 = { class: "muted" };
const _hoisted_41$1 = {
    class: "mono",
    style: { "color": "var(--text)" }
};
const _hoisted_42$1 = {
    key: 0,
    class: "panel",
    style: { "margin-bottom": "10px", "background": "var(--input)" }
};
const _hoisted_43$1 = { style: { "display": "flex", "justify-content": "flex-end", "gap": "8px", "margin-top": "8px" } };
const _hoisted_44$1 = { class: "quota-table-wrap" };
const _hoisted_45$1 = { class: "quota-table" };
const _hoisted_46$1 = { class: "quota-thumb-box" };
const _hoisted_47$1 = { style: { "font-weight": "500" } };
const _hoisted_48$1 = {
    class: "mono muted",
    style: { "font-size": "11px" }
};
const _hoisted_49$1 = { class: "badge neutral" };
const _hoisted_50$1 = ["onUpdate:modelValue"];
const _hoisted_51$1 = ["onClick"];
const _hoisted_52$1 = {
    key: 1,
    class: "capacity-bars"
};
const _hoisted_53$1 = { class: "cap-top" };
const _hoisted_54$1 = { class: "mono" };
const _hoisted_55$1 = { class: "panel" };
const _hoisted_56$1 = {
    class: "panel-head-row",
    style: { "margin-bottom": "0" }
};
const _hoisted_57$1 = {
    class: "muted",
    style: { "font-weight": "400", "margin-left": "8px" }
};
const _hoisted_58$1 = {
    key: 0,
    style: { "display": "flex", "gap": "8px" }
};
const _hoisted_59$1 = {
    key: 0,
    style: { "display": "grid", "grid-template-columns": "repeat(3, minmax(0, 1fr))", "gap": "12px", "margin-top": "12px" }
};
const _hoisted_60$1 = { class: "field-label" };
const _hoisted_61$1 = {
    key: 0,
    class: "warn-text"
};
const _hoisted_62$1 = ["disabled"];
const _hoisted_63$1 = ["disabled"];
const _hoisted_64$1 = ["disabled"];
const _hoisted_65$1 = {
    key: 0,
    class: "panel"
};
const _hoisted_66$1 = { class: "panel-head-row" };
const _hoisted_67$1 = {
    class: "strategy-cards",
    style: { "grid-template-columns": "1fr 1fr" }
};
const _hoisted_68$1 = { style: { "display": "grid", "grid-template-columns": "repeat(3, minmax(0, 1fr))", "gap": "12px", "margin-top": "14px" } };
const _hoisted_69$1 = { key: 0 };
const _hoisted_70$1 = { key: 1 };
const _hoisted_71$1 = ["value"];
const _hoisted_72$1 = {
    class: "asset-picker-grid obj-picker",
    style: { "margin-top": "8px" }
};
const _hoisted_73$1 = ["title", "onClick"];
const _hoisted_74$1 = { class: "asset-pick-thumb" };
const _hoisted_75$1 = { class: "truncate" };
const _hoisted_76$1 = { class: "muted" };
const _hoisted_77$1 = { class: "panel" };
const _hoisted_78$1 = { class: "panel-head-row" };
const _hoisted_79$1 = { style: { "display": "flex", "align-items": "center", "gap": "8px", "flex-wrap": "wrap" } };
const _hoisted_80$1 = { class: "seg-mini" };
const _hoisted_81$1 = {
    class: "btn sm ghost",
    href: "/obj",
    target: "_blank",
    title: "打开完整 GLB 网格级三维编辑器"
};
const _hoisted_82$1 = {
    class: "viewer-bar",
    style: { "margin-bottom": "12px" }
};
const _hoisted_83$1 = { class: "viewer-bar-group" };
const _hoisted_84$1 = ["disabled"];
const _hoisted_85$1 = { class: "viewer-bar-group" };
const _hoisted_86$1 = { class: "viewer-bar-group" };
const _hoisted_87$1 = ["disabled"];
const _hoisted_88$1 = { class: "obj-studio-grid" };
const _hoisted_89$1 = {
    class: "panel",
    style: { "background": "var(--panel-subtle)", "padding": "12px" }
};
const _hoisted_90$1 = { class: "panel-head-row" };
const _hoisted_91$1 = { style: { "font-size": "13px" } };
const _hoisted_92$1 = { class: "obj-target-list" };
const _hoisted_93$1 = ["onClick"];
const _hoisted_94$1 = { style: { "min-width": "0", "flex": "1" } };
const _hoisted_95$1 = { style: { "display": "flex", "align-items": "center", "gap": "6px" } };
const _hoisted_96$1 = { class: "mono muted" };
const _hoisted_97$1 = {
    class: "truncate",
    style: { "font-size": "12.5px" }
};
const _hoisted_98$1 = {
    class: "muted",
    style: { "font-size": "11px", "margin-top": "2px" }
};
const _hoisted_99$1 = { style: { "display": "flex", "gap": "2px" } };
const _hoisted_100$1 = ["title", "onClick"];
const _hoisted_101$1 = ["onClick"];
const _hoisted_102$1 = {
    key: 0,
    class: "bev-canvas-box"
};
const _hoisted_103$1 = {
    class: "frame-card",
    style: { "border": "0", "flex": "1", "background": "transparent" }
};
const _hoisted_104$1 = { style: { "display": "flex", "align-items": "center", "gap": "6px" } };
const _hoisted_105$1 = ["disabled"];
const _hoisted_106$1 = ["disabled"];
const _hoisted_107$1 = ["disabled"];
const _hoisted_108$1 = ["disabled"];
const _hoisted_109$1 = ["max", "value"];
const _hoisted_110$1 = { class: "mono" };
const _hoisted_111$1 = { class: "mono" };
const _hoisted_112$1 = { class: "obj-camera-preview" };
const _hoisted_113$1 = ["src"];
const _hoisted_114$1 = ["src"];
const _hoisted_115$1 = ["viewBox"];
const _hoisted_116$1 = ["onClick"];
const _hoisted_117$1 = ["x1", "y1", "x2", "y2", "stroke", "stroke-width"];
const _hoisted_118$1 = {
    key: 3,
    class: "obj-camera-empty"
};
const _hoisted_119$1 = {
    key: 4,
    class: "obj-camera-empty"
};
const _hoisted_120 = {
    key: 5,
    class: "obj-camera-empty"
};
const _hoisted_121 = {
    key: 6,
    class: "obj-camera-empty"
};
const _hoisted_122 = {
    key: 7,
    class: "obj-camera-empty"
};
const _hoisted_123 = {
    key: 8,
    class: "obj-camera-empty"
};
const _hoisted_124 = {
    key: 0,
    class: "muted",
    style: { "font-size": "11px", "padding": "6px 10px", "color": "var(--warn)" }
};
const _hoisted_125 = {
    key: 1,
    class: "obj-suggest-box"
};
const _hoisted_126 = {
    class: "muted",
    style: { "font-size": "11px" }
};
const _hoisted_127 = ["onClick"];
const _hoisted_128 = {
    key: 2,
    class: "obj-suggest-box"
};
const _hoisted_129 = ["onClick"];
const _hoisted_130 = { class: "bev-canvas-box" };
const _hoisted_131 = {
    class: "frame-card",
    style: { "border": "0", "flex": "1", "background": "transparent" }
};
const _hoisted_132 = { style: { "display": "flex", "gap": "4px", "align-items": "center" } };
const _hoisted_133 = { class: "mono" };
const _hoisted_147 = {
    class: "panel",
    style: { "background": "var(--panel-subtle)", "padding": "12px" }
};
const _hoisted_148 = {
    key: 0,
    class: "muted"
};
const _hoisted_149 = {
    key: 1,
    style: { "display": "flex", "flex-direction": "column", "gap": "10px" }
};
const _hoisted_150 = ["value"];
const _hoisted_151 = ["value"];
const _hoisted_152 = { class: "obj-asset-preview" };
const _hoisted_153 = {
    class: "asset-pick-thumb",
    style: { "width": "92px", "height": "64px", "flex": "none" }
};
const _hoisted_154 = { style: { "min-width": "0" } };
const _hoisted_155 = {
    style: { "display": "block", "font-size": "12px" },
    class: "truncate"
};
const _hoisted_156 = {
    class: "muted",
    style: { "font-size": "11px" }
};
const _hoisted_157 = {
    class: "asset-picker-grid obj-picker",
    style: { "margin-top": "8px", "max-height": "190px" }
};
const _hoisted_158 = ["title", "onClick"];
const _hoisted_159 = { class: "asset-pick-thumb" };
const _hoisted_160 = { class: "truncate" };
const _hoisted_161 = { class: "asset-tags" };
const _hoisted_162 = {
    key: 0,
    class: "tag-pill verified"
};
const _hoisted_163 = {
    key: 1,
    class: "tag-pill verified"
};
const _hoisted_164 = {
    key: 2,
    class: "tag-pill"
};
const _hoisted_165 = {
    class: "muted mono",
    style: { "font-size": "11.5px" }
};
const _hoisted_166 = { style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "8px" } };
const _hoisted_167 = ["disabled"];
const _hoisted_168 = {
    key: 0,
    class: "alert-box info",
    style: { "margin": "0", "font-size": "11.5px" }
};
const _hoisted_169 = {
    key: 1,
    class: "alert-box warn",
    style: { "margin": "0", "font-size": "11.5px" }
};
const _hoisted_170 = {
    key: 2,
    style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "8px" }
};
const _hoisted_171 = { style: { "display": "flex", "align-items": "center", "gap": "6px", "font-size": "12px", "color": "var(--muted)" } };
const _hoisted_172 = { class: "panel" };
const _hoisted_173 = { class: "panel-head-row" };
const _hoisted_174 = { class: "muted" };
const _hoisted_175 = {
    class: "strategy-cards",
    style: { "grid-template-columns": "1fr 1fr", "margin-bottom": "14px" }
};
const _hoisted_176 = { class: "gnd-mat-grid" };
const _hoisted_177 = ["disabled", "onClick"];
const _hoisted_178 = { class: "gnd-mat-thumb" };
const _hoisted_179 = { style: { "min-width": "0" } };
const _hoisted_180 = {
    style: { "font-size": "13px", "display": "block" },
    class: "truncate"
};
const _hoisted_181 = { class: "muted" };
const _hoisted_182 = { style: { "display": "grid", "grid-template-columns": "180px 1fr", "gap": "16px", "margin-top": "14px", "align-items": "end" } };
const _hoisted_183 = ["value"];
const _hoisted_184 = {
    key: 0,
    style: { "display": "grid", "grid-template-columns": "1fr 1fr", "gap": "12px", "margin-top": "10px" }
};
const _hoisted_185 = { class: "panel" };
const _hoisted_186 = { style: { "display": "grid", "grid-template-columns": "repeat(auto-fit, minmax(220px, 1fr))", "gap": "8px" } };
const _hoisted_187 = { class: "wb-rail" };
const _hoisted_188 = { class: "panel" };
const _hoisted_189 = {
    key: 0,
    class: "alert-box danger"
};
const _hoisted_190 = { style: { "display": "flex", "flex-direction": "column", "gap": "8px" } };
const _hoisted_191 = ["disabled"];
const _hoisted_192 = ["disabled"];
const _hoisted_193 = {
    key: 0,
    class: "panel"
};
const _hoisted_194 = {
    class: "panel-head-row",
    style: { "margin-bottom": "8px" }
};
const _hoisted_195 = {
    class: "mono",
    style: { "font-size": "12.5px" }
};
const _hoisted_196 = {
    class: "muted",
    style: { "margin-bottom": "10px" }
};
const _hoisted_197 = { style: { "color": "var(--danger)" } };
const _hoisted_198 = { style: { "display": "flex", "gap": "8px" } };
const _hoisted_199 = { class: "obj-target-list" };
const _hoisted_200 = ["onClick"];
const _hoisted_201 = { style: { "display": "flex", "align-items": "center", "gap": "10px", "min-width": "0" } };
const _hoisted_202 = { class: "quota-thumb-box" };
const _hoisted_203 = {
    class: "mono truncate",
    style: { "font-size": "12.5px" }
};
const LS_TSR_PRESET = "psim_v2_tsr_param_preset";
const _sfc_main$1 = defineComponent({
    __name: 'WorkbenchView',
    setup(__props) {
        const route = useRoute();
        const router = useRouter();
        const ui = useUiStore();
        const assetsStore = useAssetsStore();
        const tasksStore = useTasksStore();
        const moduleName = computed({
            get: () => ui.activeModule,
            set: (v) => ui.setActiveModule(v),
        });
        const workMode = ref("quick");
        const taskCustomName = ref("");
        const path = ref("");
        const country = ref("FI");
        const checkResult = ref(null);
        const submitting = ref(false);
        const submitError = ref("");
        const activeJob = ref("");
        const activeJobKind = ref("tsr_walk");
        const progress = ref({});
        let pollTimer = null;
        const tsrMode = ref("auto");
        const selectedPinClass = ref("");
        const pinSearch = ref("");
        const selectedTemplate = ref("");
        const quotaRows = ref([]);
        const quotaSearch = ref("");
        const parentJob = ref("");
        const parentFillMode = ref("shortfall_only");
        const parentOriginalPath = ref("");
        const showAddSignDrawer = ref(false);
        const addSignSearch = ref("");
        const showQuotaJsonModal = ref(false);
        const quotaImportText = ref("");
        const savingTemplate = ref(false);
        const newTemplateName = ref("");
        const showAdvanced = ref(false);
        const tsrLimit = ref(500);
        const tsrConf = ref(0.25);
        const tsrMinSign = ref(16);
        const SHAPE_CN = {
            circle: "圆形",
            rect_or_square: "方/矩形",
            rect: "矩形",
            square: "方形",
            triangle: "三角形",
            triangle_up: "正三角",
            octagon: "八角形",
            diamond: "菱形",
            hexagon: "六角形",
        };
        const classOptions = computed(() => {
            const cc = country.value.trim().toUpperCase();
            const row = assetsStore.tsrCountries.find((c) => c.country === cc);
            const all = row ? row.classes || [] : [];
            const q = pinSearch.value.trim().toLowerCase();
            return q ? all.filter((c) => c.toLowerCase().includes(q)) : all;
        });
        const pinClassVisible = computed(() => classOptions.value.slice(0, 160));
        const objPickerAssets = computed(() => assetsStore.objFlatAssets.slice(0, 180));
        function objAssetThumb(a) {
            const cls = a.class || a.category || "car";
            const key = String(a.uid || "").startsWith("OBS/") ? a.uid : `CANON/${cls}`;
            return `/api/assets/image?module=obj&kind=canon3d&key=${encodeURIComponent(key)}&file=${encodeURIComponent(String(a.uid || "") + ".glb")}`;
        }
        const addableSigns = computed(() => {
            const existing = new Set(quotaRows.value.map((r) => r.class));
            const cc = country.value.trim().toUpperCase();
            const row = assetsStore.tsrCountries.find((c) => c.country === cc);
            const all = row ? row.classes || [] : [];
            const q = addSignSearch.value.trim().toLowerCase();
            return all
                .filter((c) => !existing.has(c) && (!q || c.toLowerCase().includes(q)))
                .slice(0, 80);
        });
        const filteredQuotaRows = computed(() => {
            const q = quotaSearch.value.trim().toLowerCase();
            if (!q)
                return quotaRows.value;
            return quotaRows.value.filter((r) => String(r.class).toLowerCase().includes(q) || String(r.label_zh || "").toLowerCase().includes(q));
        });
        const quotaTotal = computed(() => quotaRows.value.reduce((sum, r) => sum + Math.max(0, Number(r.quota) || 0), 0));
        const selectedTemplateInfo = computed(() => assetsStore.quotaTemplates.find((t) => t.id === selectedTemplate.value) || null);
        const requestedFamilies = computed(() => {
            const out = {};
            for (const r of quotaRows.value) {
                const f = r.shape_family || r.shape || "circle";
                out[f] = (out[f] || 0) + Math.max(0, Number(r.quota) || 0);
            }
            return out;
        });
        const capacityItems = computed(() => {
            const cap = selectedTemplateInfo.value?.capacity || {};
            const keys = new Set([...Object.keys(cap).filter((k) => k !== "images_total"), ...Object.keys(requestedFamilies.value)]);
            return Array.from(keys).map((k) => {
                const avail = Number(cap[k] || 0);
                const need = Number(requestedFamilies.value[k] || 0);
                return {
                    key: k,
                    label: SHAPE_CN[k] || k,
                    avail,
                    need,
                    over: avail > 0 && need > avail,
                    pct: avail > 0 ? Math.min(100, Math.round((need / avail) * 100)) : 0,
                };
            });
        });
        function applyTemplate(id) {
            const t = assetsStore.quotaTemplates.find((x) => x.id === id);
            if (t) {
                quotaRows.value = t.classes.map((c) => ({ ...c }));
                if (t.country)
                    country.value = t.country;
            }
        }
        function addSignToQuota(cls) {
            const cc = country.value.trim().toUpperCase() || "FI";
            quotaRows.value.unshift({
                class: cls,
                label_zh: cls,
                shape: "circle",
                shape_family: "circle",
                material: `${cc}/${cls}.png`,
                quota: 20,
            });
            ui.toast(`已添加标牌 ${cls}`, "success");
        }
        function removeQuotaRow(cls) {
            quotaRows.value = quotaRows.value.filter((r) => r.class !== cls);
        }
        function setAllQuota(v) {
            quotaRows.value.forEach((r) => {
                r.quota = v;
            });
        }
        function exportQuotaJson() {
            const obj = {
                dataset_id: selectedTemplate.value || `${country.value}_CUSTOM`,
                country: country.value.trim().toUpperCase(),
                classes: quotaRows.value.map((r) => ({
                    class: r.class,
                    label_zh: r.label_zh || r.class,
                    material: r.material || `${country.value}/${r.class}.png`,
                    shape: r.shape || "circle",
                    shape_family: r.shape_family || r.shape || "circle",
                    quota: Math.max(0, Number(r.quota) || 0),
                })),
            };
            const blob = new Blob([JSON.stringify(obj, null, 2)], { type: "application/json" });
            const a = document.createElement("a");
            a.href = URL.createObjectURL(blob);
            a.download = `${obj.dataset_id}_quota.json`;
            a.click();
            setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        }
        function importQuotaJson() {
            try {
                const d = JSON.parse(quotaImportText.value);
                const list = Array.isArray(d) ? d : d.classes;
                if (!Array.isArray(list))
                    throw new Error("JSON 需包含 classes 数组");
                quotaRows.value = list.map((c) => ({
                    class: c.class,
                    label_zh: c.label_zh || c.class,
                    shape: c.shape || "circle",
                    shape_family: c.shape_family || c.shape || "circle",
                    material: c.material || `${country.value}/${c.class}.png`,
                    quota: Math.max(0, Number(c.quota) || 0),
                }));
                if (d.country)
                    country.value = String(d.country).toUpperCase();
                showQuotaJsonModal.value = false;
                quotaImportText.value = "";
                ui.toast(`成功导入 ${quotaRows.value.length} 类配额`, "success");
            }
            catch (e) {
                ui.toast("JSON 解析失败：" + String(e.message || e), "error");
            }
        }
        async function saveQuotaAsTemplate() {
            const name = newTemplateName.value.trim();
            if (!name) {
                ui.toast("请输入要保存的配额模板名称", "warn");
                return;
            }
            savingTemplate.value = true;
            try {
                const r = await fetch("/api/tsr/quota_templates", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        name,
                        country: country.value.trim().toUpperCase(),
                        base_template_id: selectedTemplate.value,
                        classes: quotaRows.value,
                    }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "保存模板失败");
                await assetsStore.ensureQuotaTemplates(true);
                selectedTemplate.value = d.id;
                newTemplateName.value = "";
                ui.toast(`配额模板「${name}」已保存`, "success");
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
            finally {
                savingTemplate.value = false;
            }
        }
        function resetTsrParams() {
            tsrLimit.value = 500;
            tsrConf.value = 0.25;
            tsrMinSign.value = 16;
            ui.toast("已恢复 TSR 推荐默认参数", "info");
        }
        function saveTsrPreset() {
            localStorage.setItem(LS_TSR_PRESET, JSON.stringify({ limit: tsrLimit.value, conf: tsrConf.value, minSign: tsrMinSign.value }));
            ui.toast("已保存自定义高级参数模板", "success");
        }
        const objAssetMode = ref("random");
        const objRandomCount = ref(2);
        const objSelectedUid = ref("");
        const objTrajectory = ref("follow_road");
        const objOpacity = ref(1.5);
        const objTargets = ref([]);
        const activeTargetId = ref("");
        const bevTool = ref("move");
        const showBev3dBox = ref(true);
        const showBevPlan = ref(true);
        const bevZoom = ref(1);
        const preflightChecking = ref(false);
        const preflightMsg = ref("");
        const preflightOk = ref(null);
        const objScene = ref(null);
        const objSceneLoading = ref(false);
        const objSceneError = ref("");
        const objPreview = ref(null);
        const objPreviewFrameScene = ref(null);
        const objPreviewFrame = ref(0);
        const objPreviewLoading = ref(false);
        const objPreviewError = ref("");
        const objPreviewPlaying = ref(false);
        let objPreviewTimer = null;
        const objSuggestions = ref([]);
        const objSuggesting = ref(false);
        const objSuggestMsg = ref("");
        const objBevHost = ref(null);
        let objBevEditor = null;
        let objBevSyncing = false;
        let objBevMounting = false;
        const objRenderPreviewUrl = ref("");
        const objRenderPreviewPending = ref(false);
        const objRenderPreviewLoading = ref(false);
        const objRenderPreviewError = ref("");
        const objRenderPreviewFirst = ref("");
        const OBJ_BOX_EDGES = [
            [0, 1], [1, 2], [2, 3], [3, 0],
            [4, 5], [5, 6], [6, 7], [7, 4],
            [0, 4], [1, 5], [2, 6], [3, 7],
        ];
        const activeObjTarget = computed(() => objTargets.value.find((t) => t.id === activeTargetId.value) || null);
        function createTargetFromAsset(asset, idxOffset = 0) {
            const isStatic = asset.motion_group === "static";
            const isFixedPed = Boolean(asset.fixed_pose) && (asset.class === "pedestrian" || String(asset.uid).includes("ped"));
            return {
                id: `tgt_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
                uid: asset.uid,
                name: asset.display_name || readableObjGroup(`CANON/${asset.class || "car"}`),
                category: asset.class || "car",
                motionGroup: isStatic ? "static" : "dynamic",
                fixedPose: Boolean(asset.fixed_pose),
                wheelCount: asset.wheel_count || 0,
                poseCycle: Boolean(asset.pose_cycle),
                lwh: asset.lwh || [4.6, 1.9, 1.5],
                x: Math.min(80, 18 + idxOffset * 10),
                y: idxOffset % 2 === 0 ? 0 : idxOffset % 4 === 1 ? -3.5 : 3.5,
                yaw: 0,
                speedKmh: isStatic || isFixedPed ? 0 : 20,
                speedMode: isStatic ? "absolute" : "relative",
                routeRef: isStatic ? "world" : "road",
                visible: true,
                locked: false,
            };
        }
        function addObjTarget(preferredUid) {
            if (objTargets.value.length >= 6) {
                ui.toast("单场景最多摆放 6 个仿真目标", "warn");
                return;
            }
            const pool = assetsStore.objFlatAssets;
            if (!pool.length) {
                ui.toast("正在加载 OBJ 3D 素材库，请稍候", "info");
                return;
            }
            const picked = (preferredUid && pool.find((a) => a.uid === preferredUid)) ||
                pool[objTargets.value.length % pool.length];
            const t = createTargetFromAsset(picked, objTargets.value.length);
            objTargets.value.push(t);
            activeTargetId.value = t.id;
        }
        function duplicateObjTarget(t) {
            if (objTargets.value.length >= 6) {
                ui.toast("最多支持 6 个场景目标", "warn");
                return;
            }
            const copy = {
                ...t,
                id: `tgt_${Date.now()}_cp`,
                x: Math.min(180, Number((t.x + 6).toFixed(1))),
                y: Math.max(-20, Math.min(20, Number((t.y + 1.8).toFixed(1)))),
            };
            objTargets.value.push(copy);
            activeTargetId.value = copy.id;
        }
        function removeObjTarget(id) {
            objTargets.value = objTargets.value.filter((t) => t.id !== id);
            if (activeTargetId.value === id) {
                activeTargetId.value = objTargets.value[0]?.id || "";
            }
        }
        function changeTargetAsset(t, newUid) {
            const a = assetsStore.objFlatAssets.find((x) => x.uid === newUid);
            if (!a)
                return;
            t.uid = a.uid;
            t.name = a.display_name || a.uid;
            t.category = a.class || "car";
            t.motionGroup = a.motion_group === "static" ? "static" : "dynamic";
            t.fixedPose = Boolean(a.fixed_pose);
            t.wheelCount = a.wheel_count || 0;
            t.poseCycle = Boolean(a.pose_cycle);
            t.lwh = a.lwh || [4.5, 1.9, 1.5];
            if (t.motionGroup === "static") {
                t.speedKmh = 0;
                t.speedMode = "absolute";
                t.routeRef = "world";
            }
        }
        const bevCollisions = computed(() => {
            const bad = new Set();
            const vis = objTargets.value.filter((t) => t.visible);
            for (let i = 0; i < vis.length; i++) {
                for (let j = i + 1; j < vis.length; j++) {
                    const a = vis[i];
                    const b = vis[j];
                    const dx = Math.abs(a.x - b.x);
                    const dy = Math.abs(a.y - b.y);
                    if (dx < (a.lwh[0] + b.lwh[0]) * 0.55 && dy < (a.lwh[1] + b.lwh[1]) * 0.55) {
                        bad.add(a.id);
                        bad.add(b.id);
                    }
                }
            }
            return bad;
        });
        async function loadObjScene() {
            const p = path.value.trim();
            if (!p) {
                objSceneError.value = "请先填写 OBJ 实拍片段路径";
                return;
            }
            objSceneLoading.value = true;
            objSceneError.value = "";
            try {
                const r = await fetch("/api/taskclip/scene", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: p }),
                });
                const d = await r.json();
                if (!r.ok || d.ok === false)
                    throw new Error(d.error || "场景读取失败");
                if (p !== path.value.trim())
                    return;
                objScene.value = d;
            }
            catch (e) {
                objScene.value = null;
                objSceneError.value = String(e.message || e);
            }
            finally {
                objSceneLoading.value = false;
            }
        }
        function stopObjPreviewPlay() {
            objPreviewPlaying.value = false;
            if (objPreviewTimer) {
                window.clearTimeout(objPreviewTimer);
                objPreviewTimer = null;
            }
        }
        async function loadObjPreviewFrame(idx) {
            const pv = objPreview.value;
            if (!pv)
                return;
            const stems = pv.stems || [];
            if (!stems.length)
                return;
            const clamped = Math.max(0, Math.min(stems.length - 1, idx));
            objPreviewLoading.value = true;
            objPreviewError.value = "";
            try {
                const r = await fetch("/api/taskclip/scene", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: pv.reference_clip || pv.path || path.value.trim(), index: clamped }),
                });
                const d = await r.json();
                if (!r.ok || d.ok === false)
                    throw new Error(d.error || "预览帧读取失败");
                objPreviewFrame.value = clamped;
                objPreviewFrameScene.value = d;
            }
            catch (e) {
                objPreviewError.value = String(e.message || e);
            }
            finally {
                objPreviewLoading.value = false;
            }
        }
        function scheduleObjPreviewTick() {
            if (!objPreviewPlaying.value)
                return;
            objPreviewTimer = window.setTimeout(async () => {
                if (!objPreviewPlaying.value || !objPreview.value)
                    return;
                const n = (objPreview.value.stems || []).length;
                if (!n)
                    return;
                const next = objPreviewFrame.value + 1 >= n ? 0 : objPreviewFrame.value + 1;
                await loadObjPreviewFrame(next);
                scheduleObjPreviewTick();
            }, 200);
        }
        function toggleObjPreviewPlay() {
            if (objPreviewPlaying.value)
                stopObjPreviewPlay();
            else {
                objPreviewPlaying.value = true;
                scheduleObjPreviewTick();
            }
        }
        function onObjPreviewSeek(ev) {
            stopObjPreviewPlay();
            loadObjPreviewFrame(Number(ev.target.value));
        }
        async function previewObjTimeline() {
            objRenderPreviewUrl.value = "";
            objRenderPreviewPending.value = false;
            objRenderPreviewLoading.value = false;
            objRenderPreviewError.value = "";
            if (!path.value.trim()) {
                ui.toast("请先填写并检查实拍片段路径", "warn");
                return;
            }
            if (!objTargets.value.length) {
                ui.toast("请至少添加 1 个场景目标", "warn");
                return;
            }
            stopObjPreviewPlay();
            objPreviewLoading.value = true;
            objPreviewError.value = "";
            try {
                const placements = objTargets.value
                    .filter((t) => t.visible)
                    .map((t) => ({
                    uid: t.uid, x: t.x, y: t.y, yaw: t.yaw,
                    speed: t.motionGroup === "static" ? 0 : Number((t.speedKmh / 3.6).toFixed(2)),
                    speed_mode: t.motionGroup === "static" ? "absolute" : t.speedMode,
                    route_reference: t.motionGroup === "static" ? "world" : t.routeRef,
                }));
                const r = await fetch("/api/taskclip/timeline", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: path.value.trim(), placements }),
                });
                const d = await r.json();
                if (!r.ok || d.ok === false)
                    throw new Error(d.error || "整段预览计算失败");
                objPreview.value = d;
                (d.resolved_placements || []).forEach((p, i) => {
                    const t = objTargets.value.filter((x) => x.visible)[i];
                    if (!t)
                        return;
                    if (Array.isArray(p.route) && p.route.length)
                        t.route = p.route;
                    if (t.routeRef === "road" && p.yaw != null)
                        t.yaw = Number(p.yaw);
                });
                objPreviewFrameScene.value = null;
                objPreviewFrame.value = 0;
                await loadObjPreviewFrame(0);
            }
            catch (e) {
                objPreview.value = null;
                objPreviewError.value = String(e.message || e);
                ui.toast(objPreviewError.value, "error");
            }
            finally {
                objPreviewLoading.value = false;
            }
        }
        function objPlacementsForApi() {
            return objTargets.value.filter((t) => t.visible).map((t) => ({
                uid: t.uid, x: t.x, y: t.y, yaw: t.yaw,
                speed: t.motionGroup === "static" ? 0 : Number((t.speedKmh / 3.6).toFixed(2)),
                speed_mode: t.motionGroup === "static" ? "absolute" : t.speedMode,
                route_reference: t.motionGroup === "static" ? "world" : t.routeRef,
                route: t.route?.length ? t.route : undefined,
            }));
        }
        async function recommendObjRoutes() {
            if (!path.value.trim()) {
                ui.toast("请先填写并检查实拍片段路径", "warn");
                return;
            }
            objSuggesting.value = true;
            objSuggestMsg.value = "";
            objSuggestions.value = [];
            try {
                const r = await fetch("/api/taskclip/recommend", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: path.value.trim(), placements: objPlacementsForApi() }),
                });
                const d = await r.json();
                if (!r.ok || d.ok === false)
                    throw new Error(d.error || "推荐路线失败");
                objSuggestions.value = d.suggestions || [];
                objSuggestMsg.value = objSuggestions.value.length ? "选择一条建议应用并重新预览" : (d.message || "当前路线不需要修正");
            }
            catch (e) {
                objSuggestMsg.value = String(e.message || e);
            }
            finally {
                objSuggesting.value = false;
            }
        }
        function applyObjSuggestion(s) {
            const list = s.placements || [];
            list.forEach((p, i) => {
                const t = objTargets.value.filter((x) => x.visible)[i];
                if (!t)
                    return;
                if (p.x != null)
                    t.x = Number(p.x);
                if (p.y != null)
                    t.y = Number(p.y);
                if (p.yaw != null)
                    t.yaw = Number(p.yaw);
                if (p.speed_mode)
                    t.speedMode = p.speed_mode;
                if (p.speed != null && t.motionGroup !== "static")
                    t.speedKmh = Math.round(Number(p.speed) * 3.6);
                if (p.route_reference)
                    t.routeRef = p.route_reference === "world" ? "world" : "road";
                if (Array.isArray(p.route))
                    t.route = p.route;
            });
            objSuggestMsg.value = "已应用路线建议，正在重新计算整段预览…";
            previewObjTimeline();
        }
        async function roadAlignObj() {
            const t = activeObjTarget.value;
            if (!t) {
                ui.toast("请先选择一个场景目标", "warn");
                return;
            }
            try {
                const r = await fetch("/api/taskclip/road-route", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: path.value.trim(), placements: [objPlacementsForApi()[objTargets.value.filter((x) => x.visible).indexOf(t)]] }),
                });
                const d = await r.json();
                if (!r.ok || d.ok === false)
                    throw new Error(d.error || "沿路对齐失败");
                const p = (d.placements || [])[0];
                if (p) {
                    if (p.x != null)
                        t.x = Number(p.x);
                    if (p.y != null)
                        t.y = Number(p.y);
                    if (p.yaw != null)
                        t.yaw = Number(p.yaw);
                    if (Array.isArray(p.route))
                        t.route = p.route;
                    t.routeRef = "road";
                    objSuggestMsg.value = d.message || "已按道路方向对齐";
                    previewObjTimeline();
                }
            }
            catch (e) {
                objSuggestMsg.value = String(e.message || e);
            }
        }
        function toObjBevItem(t) {
            return {
                ...t,
                class: t.category,
                display_name: t.name,
                motion_group: t.motionGroup,
                fixed_pose: t.fixedPose,
                wheel_count: t.wheelCount,
                pose_cycle: t.poseCycle,
                speed: t.motionGroup === "static" ? 0 : Number((t.speedKmh / 3.6).toFixed(2)),
                speed_mode: t.speedMode,
                route_reference: t.routeRef,
                route: t.route,
            };
        }
        function syncObjBev3d() {
            if (!objBevEditor)
                return;
            try {
                objBevSyncing = true;
                const selected = objTargets.value.findIndex((x) => x.id === activeTargetId.value);
                objBevEditor.sync(objTargets.value.map(toObjBevItem), selected);
            }
            catch (_) { }
            finally {
                objBevSyncing = false;
            }
        }
        async function mountObjBev3d() {
            if (objBevEditor || objBevMounting || !objBevHost.value)
                return;
            objBevMounting = true;
            try {
                if (!window.ObjBevEditor) {
                    await import('../../../../../../../static/obj_bev3d.js?fusion=v2');
                }
                const Cls = window.ObjBevEditor;
                if (!Cls || !objBevHost.value)
                    return;
                objBevEditor = new Cls(objBevHost.value, (_i, p) => {
                    const t = objTargets.value[_i];
                    if (!t)
                        return;
                    if (p.x != null)
                        t.x = Number(p.x);
                    if (p.y != null)
                        t.y = Number(p.y);
                    if (p.yaw != null)
                        t.yaw = Number(p.yaw);
                    if (p.route_reference)
                        t.routeRef = p.route_reference === "world" ? "world" : "road";
                    if (Array.isArray(p.route))
                        t.route = p.route;
                    if (p.speed_mode)
                        t.speedMode = p.speed_mode;
                    if (p.speed != null && t.motionGroup !== "static")
                        t.speedKmh = Math.round(Number(p.speed) * 3.6);
                    if (!objBevSyncing)
                        nextTick(() => syncObjBev3d());
                }, (_i) => {
                    const t = objTargets.value[_i];
                    if (t)
                        activeTargetId.value = t.id;
                });
                syncObjBev3d();
                window.setTimeout(() => syncObjBev3d(), 700);
                window.setTimeout(() => syncObjBev3d(), 1800);
            }
            catch (e) {
                ui.toast("3D GLB BEV 加载失败：" + String(e.message || e), "error");
            }
            finally {
                objBevMounting = false;
            }
        }
        function seekObjPreviewEvent(ev) {
            stopObjPreviewPlay();
            loadObjPreviewFrame(Number(ev?.frame ?? 0));
        }
        const cameraScene = computed(() => objPreviewFrameScene.value || objScene.value);
        function onDataChecked(ev) {
            checkResult.value = ev;
            if (moduleName.value === "obj")
                loadObjScene();
        }
        const objCameraProjection = computed(() => {
            const scene = cameraScene.value;
            const pr = scene?.projection;
            if (!scene || !Array.isArray(pr) || pr.length < 3)
                return [];
            return objTargets.value.filter((t) => t.visible).map((t) => {
                const [L, W, H] = t.lwh || [4.6, 1.9, 1.5];
                const ca = Math.cos((t.yaw * Math.PI) / 180);
                const sa = Math.sin((t.yaw * Math.PI) / 180);
                const pts = [];
                for (const z of [0, H]) {
                    for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
                        const lx = (sx * L) / 2, ly = (sy * W) / 2;
                        const X = t.x + lx * ca - ly * sa;
                        const Y = t.y + lx * sa + ly * ca;
                        const Z = z + 0.02;
                        const u = pr[0][0] * X + pr[0][1] * Y + pr[0][2] * Z + pr[0][3];
                        const v = pr[1][0] * X + pr[1][1] * Y + pr[1][2] * Z + pr[1][3];
                        const w = pr[2][0] * X + pr[2][1] * Y + pr[2][2] * Z + pr[2][3];
                        pts.push(w > 0 && Number.isFinite(u / w) && Number.isFinite(v / w) ? { x: u / w, y: v / w } : null);
                    }
                }
                return { id: t.id, name: t.name, points: pts, active: activeTargetId.value === t.id, collision: bevCollisions.value.has(t.id) };
            });
        });
        async function runObjPreflight() {
            if (!path.value.trim()) {
                ui.toast("请先填写并检查实拍片段路径", "warn");
                return;
            }
            if (!objTargets.value.length) {
                ui.toast("请至少添加 1 个场景目标", "warn");
                return;
            }
            preflightChecking.value = true;
            preflightMsg.value = "";
            preflightOk.value = null;
            try {
                const placements = objTargets.value
                    .filter((t) => t.visible)
                    .map((t) => ({
                    uid: t.uid,
                    x: t.x,
                    y: t.y,
                    yaw: t.yaw,
                    speed: t.motionGroup === "static" ? 0 : Number((t.speedKmh / 3.6).toFixed(2)),
                    speed_mode: t.motionGroup === "static" ? "absolute" : t.speedMode,
                    route_reference: t.motionGroup === "static" ? "world" : t.routeRef,
                }));
                const r = await fetch("/api/taskclip/preflight", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ path: path.value.trim(), placements }),
                });
                const d = await r.json();
                if (!r.ok || d.ok === false)
                    throw new Error(d.error || "预检未通过");
                preflightOk.value = true;
                preflightMsg.value = "三维接地、自车轨迹与点云碰撞预检全部通过";
                ui.toast("OBJ 场景预检通过", "success");
            }
            catch (e) {
                preflightOk.value = false;
                preflightMsg.value = String(e.message || e);
            }
            finally {
                preflightChecking.value = false;
            }
        }
        function onWorkbenchKey(ev) {
            if (moduleName.value !== "obj" || workMode.value !== "pro")
                return;
            const tag = ev.target?.tagName;
            if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || showAddSignDrawer.value)
                return;
            if (ev.key === "g" || ev.key === "G")
                bevTool.value = "move";
            else if (ev.key === "r" || ev.key === "R")
                bevTool.value = "rotate";
            else if (ev.key === "b" || ev.key === "B")
                showBev3dBox.value = !showBev3dBox.value;
            else if ((ev.ctrlKey || ev.metaKey) && (ev.key === "d" || ev.key === "D")) {
                ev.preventDefault();
                if (activeObjTarget.value)
                    duplicateObjTarget(activeObjTarget.value);
            }
            else if (ev.key === "Escape") {
                bevTool.value = "move";
            }
        }
        const gndMarkingMode = ref("replace");
        const gndMaterial = ref("lane_dashed_white");
        const gndLanes = ref(3);
        const showGndAdv = ref(false);
        const gndDash = ref(0);
        const gndStop = ref(0);
        const gndCheckItems = [
            { name: "1. 原标线擦除残留检测", mode: "产后人工复核" },
            { name: "2. 自车引擎盖静态掩码遮挡保护", mode: "自动启用" },
            { name: "3. 真实车辆与行人动态遮挡", mode: "产后人工复核" },
            { name: "4. 标线透视与实测道路方向对齐", mode: "自动启用" },
            { name: "5. 可行驶区域重合情况核查", mode: "自动启用" },
            { name: "6. 标线 Mask 与实际输出一致性", mode: "自动门禁" },
            { name: "7. 序列帧间世界系位置稳定性", mode: "KISS-ICP 保障" },
        ];
        const readinessSteps = computed(() => {
            const hasPath = Boolean(path.value.trim());
            const checked = Boolean(checkResult.value);
            const step1 = {
                title: "① 数据来源",
                ok: hasPath,
                status: checked ? "✓ 已检查通过" : hasPath ? "已填写（建议点击检查）" : "待填写路径",
                reason: !hasPath ? "请选择或粘贴服务器挂载数据目录" : "",
            };
            if (moduleName.value === "tsr") {
                const stratName = tsrMode.value === "auto" ? "自动匹配" : tsrMode.value === "pin" ? "指定标牌" : "按类配额";
                const assetOk = tsrMode.value === "auto" ||
                    (tsrMode.value === "pin" && Boolean(selectedPinClass.value)) ||
                    (tsrMode.value === "quota" && quotaTotal.value > 0);
                return [
                    step1,
                    { title: "② 仿真策略", ok: true, status: `✓ ${stratName}`, reason: "" },
                    {
                        title: "③ 素材与配额",
                        ok: assetOk,
                        status: tsrMode.value === "auto"
                            ? `✓ ${country.value} 同形状自动匹配`
                            : tsrMode.value === "pin"
                                ? selectedPinClass.value || "未选择"
                                : `✓ 已配 ${quotaTotal.value} 个目标`,
                        reason: !assetOk
                            ? tsrMode.value === "pin"
                                ? "请选择要替换的目标标牌"
                                : "配额目标总量需大于 0"
                            : "",
                    },
                    {
                        title: "④ 高级参数",
                        ok: true,
                        status: tsrMode.value === "quota" ? "严格配额流水线" : `conf ${tsrConf.value} · ≥${tsrMinSign.value}px`,
                        reason: "",
                    },
                ];
            }
            if (moduleName.value === "obj") {
                const isPro = workMode.value === "pro";
                const hasTgt = isPro
                    ? objTargets.value.filter((t) => t.visible).length > 0
                    : objAssetMode.value === "random" || Boolean(objSelectedUid.value);
                const collide = isPro && bevCollisions.value.size > 0;
                return [
                    step1,
                    {
                        title: "② 仿真模式",
                        ok: true,
                        status: isPro ? "✓ 精细场景摆放" : `✓ 快速仿真 (${objTrajectory.value})`,
                        reason: "",
                    },
                    {
                        title: "③ 3D 目标与运动约束",
                        ok: hasTgt && !collide,
                        status: isPro ? `${objTargets.value.length} 个场景目标` : objAssetMode.value === "random" ? `自动精选 ${objRandomCount.value} 个` : objSelectedUid.value || "待选",
                        reason: !hasTgt ? "请至少选择或添加 1 个 3D 目标" : collide ? "BEV 中存在目标包围盒重叠，请调整位置" : "",
                    },
                    {
                        title: "④ 渲染管线",
                        ok: true,
                        status: `光线合成 · 强度 ${objOpacity.value}`,
                        reason: "",
                    },
                ];
            }
            return [
                step1,
                {
                    title: "② 标线处理方式",
                    ok: true,
                    status: gndMarkingMode.value === "replace" ? "✓ 擦除原标线并重绘" : "✓ 保留原标线并叠加",
                    reason: "",
                },
                {
                    title: "③ 标线素材与车道",
                    ok: Boolean(gndMaterial.value),
                    status: `${gndMaterial.value} · ${gndLanes.value} 车道`,
                    reason: "",
                },
                {
                    title: "④ 专属遮挡保护",
                    ok: true,
                    status: "引擎盖保护 + KISS-ICP 世界系",
                    reason: "",
                },
            ];
        });
        const canSubmit = computed(() => readinessSteps.value.every((s) => s.ok) && !submitting.value);
        async function pollProgress() {
            if (!activeJob.value)
                return;
            try {
                const url = activeJobKind.value === "tsr_quota"
                    ? `/api/tsr/quota_progress?job=${encodeURIComponent(activeJob.value)}`
                    : activeJobKind.value === "tsr_walk"
                        ? `/api/tsr/walk_progress?job=${encodeURIComponent(activeJob.value)}`
                        : `/api/taskclip/status?job=${encodeURIComponent(activeJob.value)}`;
                const r = await fetch(url, { cache: "no-store" });
                if (r.ok) {
                    progress.value = await r.json();
                    const phase = String(progress.value.phase || progress.value.state || "");
                    if (["done", "failed", "stopped", "cancelled"].includes(phase)) {
                        if (pollTimer)
                            window.clearTimeout(pollTimer);
                        pollTimer = null;
                        submitting.value = false;
                        if (objRenderPreviewPending.value) {
                            objRenderPreviewPending.value = false;
                            objRenderPreviewLoading.value = false;
                            if (phase === "done" && objRenderPreviewFirst.value) {
                                objRenderPreviewUrl.value =
                                    `/api/render_job_image?job=${encodeURIComponent(activeJob.value)}&name=${encodeURIComponent(objRenderPreviewFirst.value + "_obj.jpg")}&max=1920`;
                                objRenderPreviewError.value = "";
                            }
                            else if (phase !== "done") {
                                objRenderPreviewError.value = progress.value.error || "首帧正式渲染失败";
                            }
                        }
                        tasksStore.fetchAll(true);
                        return;
                    }
                }
            }
            catch { }
            pollTimer = window.setTimeout(pollProgress, 2500);
        }
        function progressPct() {
            const p = progress.value || {};
            const phase = p.phase || p.state || "";
            if (phase === "done")
                return 100;
            if (phase === "failed")
                return 100;
            if (phase === "staging")
                return 88;
            if (phase === "xml")
                return 75;
            if (phase === "auditing")
                return 55;
            if (Number(p.total || p.frames) > 0) {
                return Math.max(5, Math.min(99, Math.round((Number(p.done || 0) / Number(p.total || p.frames)) * 100)));
            }
            if (phase === "running")
                return 28;
            if (phase === "queued")
                return 8;
            return 0;
        }
        async function submitSimulation(previewFirstFrame = false) {
            if (submitting.value)
                return;
            submitError.value = "";
            if (!path.value.trim() && !(moduleName.value === "tsr" && tsrMode.value === "quota" && parentFillMode.value === "shortfall_only")) {
                submitError.value = "请先填写数据来源路径";
                return;
            }
            submitting.value = true;
            activeJob.value = "";
            progress.value = {};
            try {
                let res;
                if (moduleName.value === "tsr") {
                    const poolId = String(route.query.pool_id || "");
                    if (poolId && String(route.query.source || "").trim() !== path.value.trim()) {
                        throw new Error("清洗池路径已改变，请重新从清洗池进入，避免误扫整个目录");
                    }
                    if (poolId && tsrMode.value === "quota" && !quotaRows.value.some(x => Number(x.quota) > 0)) {
                        throw new Error("请先设置正整数配额");
                    }
                    if (tsrMode.value === "quota" && !poolId) {
                        res = await fetch("/api/tsr/quota_start", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                template_id: selectedTemplate.value,
                                quotas: Object.fromEntries(quotaRows.value.map((x) => [x.class, Math.max(0, Number(x.quota) || 0)])),
                                parent_job: parentJob.value || undefined,
                            }),
                        });
                        activeJobKind.value = "tsr_quota";
                    }
                    else {
                        res = await fetch("/api/tsr/walk", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                root: path.value.trim(),
                                pool_id: poolId || undefined,
                                quotas: tsrMode.value === "quota" ? Object.fromEntries(quotaRows.value.filter(x => Number(x.quota) > 0).map(x => [x.class, Number(x.quota)])) : undefined,
                                country: country.value.trim().toUpperCase(),
                                limit: tsrMode.value === "quota" ? 0 : Number(tsrLimit.value) || 500,
                                conf: Number(tsrConf.value) || 0.25,
                                min_sign: Number(tsrMinSign.value) || 16,
                                vary_class: true,
                                pin_class: tsrMode.value === "pin" ? selectedPinClass.value : "",
                                pin_material: tsrMode.value === "pin" ? `${selectedPinClass.value}.png` : "",
                            }),
                        });
                        activeJobKind.value = "tsr_walk";
                    }
                }
                else if (moduleName.value === "obj") {
                    const payload = {
                        module: "obj",
                        clip_uid: String(route.query.clip_uid || "") || undefined,
                        path: path.value.trim(),
                        country: country.value.trim().toUpperCase() || "CN",
                        opacity_strength: Number(objOpacity.value) || 1.5,
                        preview_first_frame: previewFirstFrame,
                    };
                    if (previewFirstFrame) {
                        payload.require_lidar_motion = true;
                        payload.trajectory = "follow_road";
                    }
                    if (workMode.value === "pro") {
                        const vis = objTargets.value.filter((t) => t.visible);
                        if (!vis.length)
                            throw new Error("请至少保留 1 个可见的场景目标");
                        payload.placements = vis.map((t) => ({
                            uid: t.uid,
                            x: t.x,
                            y: t.y,
                            yaw: t.yaw,
                            speed: t.motionGroup === "static" ? 0 : Number((t.speedKmh / 3.6).toFixed(2)),
                            speed_mode: t.motionGroup === "static" ? "absolute" : t.speedMode,
                            route_reference: t.motionGroup === "static" ? "world" : t.routeRef,
                        }));
                    }
                    else {
                        payload.asset_mode = objAssetMode.value === "random" ? "random" : "manual";
                        payload.count = objRandomCount.value;
                        if (objAssetMode.value === "select" && objSelectedUid.value) {
                            payload.asset_ids = [objSelectedUid.value];
                        }
                        payload.trajectory = previewFirstFrame && objTrajectory.value === "random" ? "follow_road" : objTrajectory.value;
                    }
                    const sensorPool = !previewFirstFrame && String(route.query.sensor_pool_id || "");
                    if (sensorPool) {
                        if (path.value.trim() !== String(route.query.source || "").trim())
                            throw new Error("生产池路径已改变，请重新载入");
                        payload.sensor_pool_id = sensorPool;
                    }
                    res = await fetch(sensorPool ? "/api/taskclip/batch-start" : "/api/taskclip/start", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify(payload),
                    });
                    activeJobKind.value = "clip";
                }
                else {
                    const sensorPool = String(route.query.sensor_pool_id || "");
                    if (sensorPool && path.value.trim() !== String(route.query.source || "").trim())
                        throw new Error("生产池路径已改变，请重新载入");
                    res = await fetch(sensorPool ? "/api/taskclip/batch-start" : "/api/taskclip/start", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            module: "gnd",
                            sensor_pool_id: sensorPool || undefined,
                            clip_uid: String(route.query.clip_uid || "") || undefined,
                            path: path.value.trim(),
                            country: country.value.trim().toUpperCase() || "CN",
                            marking_mode: gndMarkingMode.value,
                            mat: gndMaterial.value,
                            lanes: Number(gndLanes.value) || 3,
                            dash: Number(gndDash.value) || 0,
                            stop: Number(gndStop.value) || 0,
                        }),
                    });
                    activeJobKind.value = "clip";
                }
                const d = await res.json();
                if (!res.ok || d.ok === false || d.error) {
                    throw new Error(d.error || `提交失败 (HTTP ${res.status})`);
                }
                const jid = d.job || d.tag || d.id || "";
                if (!jid)
                    throw new Error("任务已提交但未返回任务 ID");
                activeJob.value = jid;
                if (route.query.sensor_pool_id && !previewFirstFrame) {
                    ui.toast(`批量仿真已提交 · ${d.clips?.length || 0} 段`, "success");
                    submitting.value = false;
                    tasksStore.fetchAll(true);
                    router.push("/tasks");
                    return;
                }
                if (previewFirstFrame && moduleName.value === "obj") {
                    objRenderPreviewPending.value = true;
                    objRenderPreviewLoading.value = true;
                    objRenderPreviewError.value = "";
                    objRenderPreviewUrl.value = "";
                    objRenderPreviewFirst.value = String(d.first || "");
                }
                if (taskCustomName.value.trim()) {
                    tasksStore.updateTaskMeta(jid, { name: taskCustomName.value.trim() }).catch(() => { });
                }
                ui.toast(`仿真任务已提交：${jid}`, "success");
                tasksStore.fetchAll(true);
                pollProgress();
            }
            catch (e) {
                if (objRenderPreviewPending.value) {
                    objRenderPreviewPending.value = false;
                    objRenderPreviewLoading.value = false;
                    objRenderPreviewError.value = String(e.message || e);
                }
                submitError.value = String(e.message || e);
                submitting.value = false;
            }
        }
        watch(moduleName, async (mod) => {
            submitError.value = "";
            if (mod === "obj") {
                await assetsStore.ensureObjAssets();
                if (!objSelectedUid.value && assetsStore.objFlatAssets.length) {
                    objSelectedUid.value = assetsStore.objFlatAssets[0].uid;
                }
                if (!objTargets.value.length && assetsStore.objFlatAssets.length) {
                    addObjTarget();
                }
            }
            else if (mod === "gnd") {
                await assetsStore.ensureGndAssets();
            }
        });
        watch(objTargets, () => syncObjBev3d(), { deep: true });
        watch([moduleName, workMode], async ([mod, mode]) => {
            if (mod === "obj" && mode === "pro") {
                await nextTick();
                await mountObjBev3d();
                syncObjBev3d();
            }
        }, { immediate: true, flush: "post" });
        watch(objBevHost, (el) => {
            if (el) {
                nextTick(() => mountObjBev3d().then(() => syncObjBev3d()));
            }
        });
        onMounted(async () => {
            window.addEventListener("keydown", onWorkbenchKey);
            await nextTick();
            mountObjBev3d();
            try {
                const raw = localStorage.getItem(LS_TSR_PRESET);
                if (raw) {
                    const p = JSON.parse(raw);
                    if (p.limit)
                        tsrLimit.value = p.limit;
                    if (p.conf)
                        tsrConf.value = p.conf;
                    if (p.minSign)
                        tsrMinSign.value = p.minSign;
                }
            }
            catch { }
            const qMod = String(route.query.module || "").toLowerCase();
            if (qMod === "tsr" || qMod === "obj" || qMod === "gnd") {
                ui.setActiveModule(qMod);
            }
            if (route.query.country) {
                country.value = String(route.query.country).toUpperCase();
            }
            if (route.query.path || route.query.source) {
                path.value = String(route.query.path || route.query.source);
            }
            if (route.query.country) {
                country.value = String(route.query.country).toUpperCase();
            }
            if (route.query.pool_id) {
                ui.toast(`已从数据清洗中心载入零拷贝清洗池：${String(route.query.pool_id)}`, "success");
                setTimeout(() => {
                    if (route.query.country)
                        country.value = String(route.query.country).toUpperCase();
                }, 50);
            }
            await Promise.all([assetsStore.ensureTsrLibrary(), assetsStore.ensureQuotaTemplates()]);
            if (assetsStore.quotaTemplates.length && !selectedTemplate.value) {
                selectedTemplate.value = assetsStore.quotaTemplates[0].id;
                applyTemplate(selectedTemplate.value);
            }
            if (route.query.pin) {
                ui.setActiveModule("tsr");
                tsrMode.value = "pin";
                selectedPinClass.value = String(route.query.pin);
            }
            if (route.query.uid) {
                ui.setActiveModule("obj");
                await assetsStore.ensureObjAssets();
                objAssetMode.value = "select";
                objSelectedUid.value = String(route.query.uid);
                objTargets.value = [];
                addObjTarget(String(route.query.uid));
            }
            if (route.query.mat) {
                ui.setActiveModule("gnd");
                await assetsStore.ensureGndAssets();
                gndMaterial.value = String(route.query.mat);
            }
            if (moduleName.value === "obj") {
                await assetsStore.ensureObjAssets();
                if (!objSelectedUid.value && assetsStore.objFlatAssets.length) {
                    objSelectedUid.value = assetsStore.objFlatAssets[0].uid;
                }
                if (!objTargets.value.length && assetsStore.objFlatAssets.length) {
                    addObjTarget();
                }
            }
            else if (moduleName.value === "gnd") {
                await assetsStore.ensureGndAssets();
            }
            const pid = String(route.query.parent || route.query.copy_job || "");
            if (pid) {
                const isParent = Boolean(route.query.parent);
                if (isParent)
                    parentJob.value = pid;
                const pd = await tasksStore.fetchDetail(pid);
                if (pd) {
                    if (pd.source_root || pd.source_path) {
                        path.value = String(pd.source_root || pd.source_path);
                        parentOriginalPath.value = path.value;
                    }
                    if (pd.country)
                        country.value = pd.country;
                    if (isParent) {
                        ui.setActiveModule("tsr");
                        const t = assetsStore.quotaTemplates.find((x) => x.id === pd.dataset);
                        if (t) {
                            selectedTemplate.value = t.id;
                            applyTemplate(t.id);
                        }
                        const shortfall = pd.quota_shortfall || {};
                        quotaRows.value.forEach((r) => {
                            r.quota = Number(shortfall[r.class] || 0);
                        });
                        tsrMode.value = "quota";
                        taskCustomName.value = `${pid} 缺额补齐`;
                    }
                }
            }
        });
        onUnmounted(() => {
            window.removeEventListener("keydown", onWorkbenchKey);
            if (pollTimer)
                window.clearTimeout(pollTimer);
        });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", _hoisted_1$1, [
                createBaseVNode("div", _hoisted_2$1, [
                    createBaseVNode("div", _hoisted_3$1, [
                        _cache[68] || (_cache[68] = createBaseVNode("h1", null, "仿真工作台", -1)),
                        createBaseVNode("div", _hoisted_4$1, [
                            createBaseVNode("button", {
                                onClick: _cache[0] || (_cache[0] = ($event) => (unref(router).push({ path: '/workbench/prepare', query: { module: moduleName.value } })))
                            }, "准备数据"),
                            _cache[67] || (_cache[67] = createBaseVNode("button", { class: "active" }, "新建仿真", -1))
                        ])
                    ]),
                    createBaseVNode("div", _hoisted_5$1, [
                        createBaseVNode("div", _hoisted_6$1, [
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: workMode.value === 'quick' }),
                                onClick: _cache[1] || (_cache[1] = ($event) => (workMode.value = 'quick'))
                            }, " 快速仿真 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: workMode.value === 'pro' }),
                                onClick: _cache[2] || (_cache[2] = ($event) => (workMode.value = 'pro'))
                            }, " 精细编辑 ", 2)
                        ]),
                        createVNode(_component_router_link, {
                            class: "btn ghost",
                            to: "/tasks"
                        }, {
                            default: withCtx(() => [...(_cache[69] || (_cache[69] = [
                                    createTextVNode("任务中心", -1)
                                ]))]),
                            _: 1
                        })
                    ])
                ]),
                createCommentVNode(" 模块切换栏 (§1.2 中文名称 + 英文缩写) "),
                createBaseVNode("div", _hoisted_7$1, [
                    createBaseVNode("div", _hoisted_8$1, [
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: moduleName.value === 'tsr' }),
                            onClick: _cache[3] || (_cache[3] = ($event) => (moduleName.value = 'tsr'))
                        }, " 交通标牌 TSR ", 2),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: moduleName.value === 'obj' }),
                            onClick: _cache[4] || (_cache[4] = ($event) => (moduleName.value = 'obj'))
                        }, " 目标障碍物 OBJ ", 2),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: moduleName.value === 'gnd' }),
                            onClick: _cache[5] || (_cache[5] = ($event) => (moduleName.value = 'gnd'))
                        }, " 道路标线 GND ", 2)
                    ]),
                    createBaseVNode("div", _hoisted_9$1, [
                        withDirectives(createBaseVNode("input", {
                            "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => ((taskCustomName).value = $event)),
                            placeholder: "任务名称（选填）",
                            style: { "width": "220px" }
                        }, null, 512), [
                            [vModelText, taskCustomName.value]
                        ])
                    ])
                ]),
                createCommentVNode(" 父任务缺额补齐横幅 (§3.2) "),
                (parentJob.value)
                    ? (openBlock(), createElementBlock("div", _hoisted_10$1, [
                        createBaseVNode("div", _hoisted_11$1, [
                            createVNode(_sfc_main$8, {
                                name: "alert",
                                size: 16
                            }),
                            createBaseVNode("span", null, [
                                _cache[70] || (_cache[70] = createTextVNode(" 正在为父任务 ", -1)),
                                createBaseVNode("b", _hoisted_12$1, toDisplayString(parentJob.value), 1),
                                _cache[71] || (_cache[71] = createTextVNode(" 创建关联补齐子任务（独立产出目录，不覆盖原结果） ", -1))
                            ])
                        ]),
                        createBaseVNode("div", _hoisted_13$1, [
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: parentFillMode.value === 'shortfall_only' }),
                                onClick: _cache[7] || (_cache[7] = ($event) => { parentFillMode.value = 'shortfall_only'; if (parentOriginalPath.value)
                                    path.value = parentOriginalPath.value; })
                            }, " 仅补齐缺额 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                class: normalizeClass({ active: parentFillMode.value === 'swap_bg' }),
                                onClick: _cache[8] || (_cache[8] = ($event) => { parentFillMode.value = 'swap_bg'; path.value = ''; })
                            }, " 更换底图继续生成 ", 2),
                            createBaseVNode("button", {
                                type: "button",
                                onClick: _cache[9] || (_cache[9] = ($event) => (parentJob.value = ''))
                            }, "退出补齐")
                        ])
                    ]))
                    : createCommentVNode("v-if", true),
                createBaseVNode("div", {
                    class: normalizeClass(["wb-layout", { 'pro-wide': moduleName.value === 'obj' && workMode.value === 'pro' }])
                }, [
                    createCommentVNode(" 左侧主配置工作区 "),
                    createBaseVNode("div", _hoisted_14, [
                        createCommentVNode(" ① 统一数据来源组件 (§2.2) "),
                        createVNode(_sfc_main$3, {
                            modelValue: path.value,
                            "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => ((path).value = $event)),
                            country: country.value,
                            "onUpdate:country": _cache[11] || (_cache[11] = ($event) => ((country).value = $event)),
                            module: moduleName.value,
                            onChecked: onDataChecked
                        }, null, 8, ["modelValue", "country", "module"]),
                        (unref(route).query.sensor_pool_id)
                            ? (openBlock(), createElementBlock("div", _hoisted_15, " 已载入 " + toDisplayString(unref(route).query.sensor_clip_count) + " 段完整 Clip · 以下配置应用于整个生产池，逐段独立执行。 ", 1))
                            : createCommentVNode("v-if", true),
                        createCommentVNode(" ==================== TSR 配置区 (§3) ==================== "),
                        (moduleName.value === 'tsr')
                            ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                createBaseVNode("section", _hoisted_16, [
                                    createBaseVNode("div", _hoisted_17, [
                                        _cache[72] || (_cache[72] = createBaseVNode("h2", null, "② 仿真策略与素材配置", -1)),
                                        createBaseVNode("span", _hoisted_18, "算法版本 TSR v" + toDisplayString(unref(ui).versions.tsr) + " · 自动启用形状匹配与质检", 1)
                                    ]),
                                    createBaseVNode("div", _hoisted_19, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass(["strategy-card", { active: tsrMode.value === 'auto' }]),
                                            onClick: _cache[12] || (_cache[12] = ($event) => (tsrMode.value = 'auto'))
                                        }, [
                                            _cache[73] || (_cache[73] = createBaseVNode("strong", null, "● 自动匹配", -1)),
                                            createBaseVNode("span", null, "按原图检测标牌几何外形，自动匹配 " + toDisplayString(country.value || "目标国") + " 同形状素材", 1)
                                        ], 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass(["strategy-card", { active: tsrMode.value === 'pin' }]),
                                            onClick: _cache[13] || (_cache[13] = ($event) => (tsrMode.value = 'pin'))
                                        }, [...(_cache[74] || (_cache[74] = [
                                                createBaseVNode("strong", null, "● 指定标牌", -1),
                                                createBaseVNode("span", null, "仅使用选定的单一标牌素材进行定向替换验证或专项增广", -1)
                                            ]))], 2),
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: normalizeClass(["strategy-card", { active: tsrMode.value === 'quota' }]),
                                            onClick: _cache[14] || (_cache[14] = ($event) => (tsrMode.value = 'quota'))
                                        }, [...(_cache[75] || (_cache[75] = [
                                                createBaseVNode("strong", null, "● 按类配额", -1),
                                                createBaseVNode("span", null, "可视化设定多类别目标产量，自动执行审计、XML 融合与缺额核算", -1)
                                            ]))], 2)
                                    ]),
                                    createCommentVNode(" 指定标牌 "),
                                    (tsrMode.value === 'pin')
                                        ? (openBlock(), createElementBlock("div", _hoisted_20, [
                                            createBaseVNode("div", _hoisted_21$1, [
                                                createBaseVNode("div", null, [
                                                    _cache[76] || (_cache[76] = createBaseVNode("label", { class: "field-label" }, "筛选标牌关键字", -1)),
                                                    withDirectives(createBaseVNode("input", {
                                                        "onUpdate:modelValue": _cache[15] || (_cache[15] = ($event) => ((pinSearch).value = $event)),
                                                        placeholder: "输入限速 / stop / warning 过滤…",
                                                        style: { "width": "100%" }
                                                    }, null, 512), [
                                                        [vModelText, pinSearch.value]
                                                    ])
                                                ]),
                                                createBaseVNode("div", _hoisted_22$1, [
                                                    (selectedPinClass.value)
                                                        ? (openBlock(), createBlock(_sfc_main$2, {
                                                            key: 0,
                                                            src: `/api/tsr/library/thumb?country=${encodeURIComponent(country.value)}&class=${encodeURIComponent(selectedPinClass.value)}`,
                                                            label: selectedPinClass.value
                                                        }, null, 8, ["src", "label"]))
                                                        : (openBlock(), createElementBlock("div", _hoisted_23$1, "未选择"))
                                                ]),
                                                createBaseVNode("div", _hoisted_24$1, [
                                                    createTextVNode(toDisplayString(country.value) + " 共 " + toDisplayString(classOptions.value.length) + " 类 ", 1),
                                                    (classOptions.value.length > pinClassVisible.value.length)
                                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                            createTextVNode("，当前显示前 " + toDisplayString(pinClassVisible.value.length) + " 类（可输入关键字缩小范围）", 1)
                                                        ], 64))
                                                        : createCommentVNode("v-if", true),
                                                    (selectedPinClass.value)
                                                        ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                                            _cache[77] || (_cache[77] = createTextVNode(" · 已选 ", -1)),
                                                            createBaseVNode("b", _hoisted_25$1, toDisplayString(selectedPinClass.value), 1)
                                                        ], 64))
                                                        : createCommentVNode("v-if", true)
                                                ])
                                            ]),
                                            createBaseVNode("div", _hoisted_26$1, [
                                                (openBlock(true), createElementBlock(Fragment, null, renderList(pinClassVisible.value, (c) => {
                                                    return (openBlock(), createElementBlock("button", {
                                                        key: c,
                                                        type: "button",
                                                        class: normalizeClass(["asset-pick-card", { active: selectedPinClass.value === c }]),
                                                        title: c,
                                                        onClick: ($event) => (selectedPinClass.value = c)
                                                    }, [
                                                        createBaseVNode("div", _hoisted_28$1, [
                                                            createVNode(_sfc_main$2, {
                                                                src: `/api/tsr/library/thumb?country=${encodeURIComponent(country.value)}&class=${encodeURIComponent(c)}`,
                                                                label: c
                                                            }, null, 8, ["src", "label"])
                                                        ]),
                                                        createBaseVNode("span", _hoisted_29$1, toDisplayString(c), 1)
                                                    ], 10, _hoisted_27$1));
                                                }), 128)),
                                                (!pinClassVisible.value.length)
                                                    ? (openBlock(), createElementBlock("div", _hoisted_30$1, "没有匹配的标牌素材"))
                                                    : createCommentVNode("v-if", true)
                                            ])
                                        ]))
                                        : createCommentVNode("v-if", true),
                                    createCommentVNode(" 按类配额可视化表 (§3.2) "),
                                    (tsrMode.value === 'quota')
                                        ? (openBlock(), createElementBlock("div", _hoisted_31$1, [
                                            createBaseVNode("div", _hoisted_32$1, [
                                                createBaseVNode("div", _hoisted_33$1, [
                                                    _cache[78] || (_cache[78] = createBaseVNode("label", { class: "field-label" }, "配额模板（内置 FI 20×50 及自定义保存模板）", -1)),
                                                    withDirectives(createBaseVNode("select", {
                                                        "onUpdate:modelValue": _cache[16] || (_cache[16] = ($event) => ((selectedTemplate).value = $event)),
                                                        style: { "width": "100%" },
                                                        onChange: _cache[17] || (_cache[17] = ($event) => (applyTemplate(selectedTemplate.value)))
                                                    }, [
                                                        (openBlock(true), createElementBlock(Fragment, null, renderList(unref(assetsStore).quotaTemplates, (t) => {
                                                            return (openBlock(), createElementBlock("option", {
                                                                key: t.id,
                                                                value: t.id
                                                            }, toDisplayString(t.name) + " · " + toDisplayString(t.total) + " 个目标 " + toDisplayString(t.custom ? "(自定义)" : ""), 9, _hoisted_34$1));
                                                        }), 128))
                                                    ], 544), [
                                                        [vModelSelect, selectedTemplate.value]
                                                    ])
                                                ]),
                                                createBaseVNode("div", _hoisted_35$1, [
                                                    withDirectives(createBaseVNode("input", {
                                                        "onUpdate:modelValue": _cache[18] || (_cache[18] = ($event) => ((newTemplateName).value = $event)),
                                                        placeholder: "另存为新模板名称…",
                                                        style: { "width": "168px" }
                                                    }, null, 512), [
                                                        [vModelText, newTemplateName.value]
                                                    ]),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "btn secondary",
                                                        disabled: savingTemplate.value,
                                                        onClick: saveQuotaAsTemplate
                                                    }, " 保存模板 ", 8, _hoisted_36$1)
                                                ])
                                            ]),
                                            createBaseVNode("div", _hoisted_37$1, [
                                                createBaseVNode("div", _hoisted_38$1, [
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "btn sm secondary",
                                                        onClick: _cache[19] || (_cache[19] = ($event) => (showAddSignDrawer.value = true))
                                                    }, [
                                                        createVNode(_sfc_main$8, {
                                                            name: "plus",
                                                            size: 13
                                                        }),
                                                        _cache[79] || (_cache[79] = createTextVNode(" 添加标牌 ", -1))
                                                    ]),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "btn sm ghost",
                                                        onClick: _cache[20] || (_cache[20] = ($event) => (setAllQuota(50)))
                                                    }, "全部设为 50"),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "btn sm ghost",
                                                        onClick: _cache[21] || (_cache[21] = ($event) => (setAllQuota(0)))
                                                    }, "清空数量"),
                                                    withDirectives(createBaseVNode("input", {
                                                        "onUpdate:modelValue": _cache[22] || (_cache[22] = ($event) => ((quotaSearch).value = $event)),
                                                        placeholder: "搜索配额表内类别…",
                                                        style: { "height": "30px", "width": "170px", "font-size": "12px" }
                                                    }, null, 512), [
                                                        [vModelText, quotaSearch.value]
                                                    ])
                                                ]),
                                                createBaseVNode("div", _hoisted_39$1, [
                                                    createBaseVNode("span", _hoisted_40$1, [
                                                        _cache[80] || (_cache[80] = createTextVNode(" 已选 ", -1)),
                                                        createBaseVNode("b", null, toDisplayString(quotaRows.value.filter((r) => Number(r.quota) > 0).length), 1),
                                                        createTextVNode(" / " + toDisplayString(quotaRows.value.length) + " 类 · 目标总量 ", 1),
                                                        createBaseVNode("b", _hoisted_41$1, toDisplayString(quotaTotal.value.toLocaleString()), 1)
                                                    ]),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "link-btn",
                                                        onClick: _cache[23] || (_cache[23] = ($event) => (showQuotaJsonModal.value = !showQuotaJsonModal.value))
                                                    }, "导入 JSON"),
                                                    createBaseVNode("button", {
                                                        type: "button",
                                                        class: "link-btn",
                                                        onClick: exportQuotaJson
                                                    }, "导出 JSON")
                                                ])
                                            ]),
                                            (showQuotaJsonModal.value)
                                                ? (openBlock(), createElementBlock("div", _hoisted_42$1, [
                                                    _cache[81] || (_cache[81] = createBaseVNode("label", { class: "field-label" }, "粘贴配额 JSON（支持 `{\"classes\":[{\"class\":\"...\",\"quota\":50}]}`）", -1)),
                                                    withDirectives(createBaseVNode("textarea", {
                                                        "onUpdate:modelValue": _cache[24] || (_cache[24] = ($event) => ((quotaImportText).value = $event)),
                                                        rows: "4",
                                                        class: "mono",
                                                        style: { "width": "100%", "font-size": "12px" }
                                                    }, null, 512), [
                                                        [vModelText, quotaImportText.value]
                                                    ]),
                                                    createBaseVNode("div", _hoisted_43$1, [
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm ghost",
                                                            onClick: _cache[25] || (_cache[25] = ($event) => (showQuotaJsonModal.value = false))
                                                        }, "取消"),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm",
                                                            onClick: importQuotaJson
                                                        }, "解析并应用")
                                                    ])
                                                ]))
                                                : createCommentVNode("v-if", true),
                                            createBaseVNode("div", _hoisted_44$1, [
                                                createBaseVNode("table", _hoisted_45$1, [
                                                    _cache[82] || (_cache[82] = createBaseVNode("thead", null, [
                                                        createBaseVNode("tr", null, [
                                                            createBaseVNode("th", { style: { "width": "58px" } }, "素材"),
                                                            createBaseVNode("th", null, "标牌名称 / 类别 ID"),
                                                            createBaseVNode("th", { style: { "width": "96px" } }, "几何形状"),
                                                            createBaseVNode("th", { style: { "width": "110px" } }, "目标数量"),
                                                            createBaseVNode("th", { style: { "width": "48px" } })
                                                        ])
                                                    ], -1)),
                                                    createBaseVNode("tbody", null, [
                                                        (openBlock(true), createElementBlock(Fragment, null, renderList(filteredQuotaRows.value, (r) => {
                                                            return (openBlock(), createElementBlock("tr", {
                                                                key: r.class
                                                            }, [
                                                                createBaseVNode("td", null, [
                                                                    createBaseVNode("div", _hoisted_46$1, [
                                                                        createVNode(_sfc_main$2, {
                                                                            src: `/api/tsr/library/thumb?country=${encodeURIComponent(country.value)}&class=${encodeURIComponent(r.class)}`,
                                                                            label: r.class
                                                                        }, null, 8, ["src", "label"])
                                                                    ])
                                                                ]),
                                                                createBaseVNode("td", null, [
                                                                    createBaseVNode("div", _hoisted_47$1, toDisplayString(r.label_zh || r.class), 1),
                                                                    createBaseVNode("div", _hoisted_48$1, toDisplayString(r.class), 1)
                                                                ]),
                                                                createBaseVNode("td", null, [
                                                                    createBaseVNode("span", _hoisted_49$1, toDisplayString(SHAPE_CN[r.shape] || r.shape || "圆形"), 1)
                                                                ]),
                                                                createBaseVNode("td", null, [
                                                                    withDirectives(createBaseVNode("input", {
                                                                        "onUpdate:modelValue": ($event) => ((r.quota) = $event),
                                                                        type: "number",
                                                                        min: "0",
                                                                        class: "quota-num-input"
                                                                    }, null, 8, _hoisted_50$1), [
                                                                        [
                                                                            vModelText,
                                                                            r.quota,
                                                                            void 0,
                                                                            { number: true }
                                                                        ]
                                                                    ])
                                                                ]),
                                                                createBaseVNode("td", null, [
                                                                    createBaseVNode("button", {
                                                                        type: "button",
                                                                        class: "icon-btn",
                                                                        title: "移除此类别",
                                                                        onClick: ($event) => (removeQuotaRow(r.class))
                                                                    }, [
                                                                        createVNode(_sfc_main$8, {
                                                                            name: "close",
                                                                            size: 13
                                                                        })
                                                                    ], 8, _hoisted_51$1)
                                                                ])
                                                            ]));
                                                        }), 128))
                                                    ])
                                                ])
                                            ]),
                                            createCommentVNode(" 各形状底图槽位容量 vs 需求核算 "),
                                            (capacityItems.value.length)
                                                ? (openBlock(), createElementBlock("div", _hoisted_52$1, [
                                                    (openBlock(true), createElementBlock(Fragment, null, renderList(capacityItems.value, (ci) => {
                                                        return (openBlock(), createElementBlock("div", {
                                                            key: ci.key,
                                                            class: normalizeClass(["cap-item", { over: ci.over }])
                                                        }, [
                                                            createBaseVNode("div", _hoisted_53$1, [
                                                                createBaseVNode("span", null, toDisplayString(ci.label), 1),
                                                                createBaseVNode("span", _hoisted_54$1, [
                                                                    _cache[83] || (_cache[83] = createTextVNode(" 需求 ", -1)),
                                                                    createBaseVNode("b", null, toDisplayString(ci.need), 1),
                                                                    createTextVNode(" / 可用 " + toDisplayString(ci.avail || "—"), 1)
                                                                ])
                                                            ]),
                                                            createBaseVNode("div", {
                                                                class: normalizeClass(["progress-track", ci.over ? 'failed' : 'done'])
                                                            }, [
                                                                createBaseVNode("i", {
                                                                    style: normalizeStyle({ width: ci.pct + '%' })
                                                                }, null, 4)
                                                            ], 2)
                                                        ], 2));
                                                    }), 128))
                                                ]))
                                                : createCommentVNode("v-if", true)
                                        ]))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createCommentVNode(" ③ TSR 高级技术参数收纳 (§3.3) "),
                                createBaseVNode("section", _hoisted_55$1, [
                                    createBaseVNode("div", _hoisted_56$1, [
                                        createBaseVNode("button", {
                                            type: "button",
                                            class: "link-btn",
                                            style: { "font-size": "14px", "font-weight": "600", "color": "var(--text)" },
                                            onClick: _cache[26] || (_cache[26] = ($event) => (showAdvanced.value = !showAdvanced.value || workMode.value === 'pro'))
                                        }, [
                                            createBaseVNode("span", null, "③ 高级技术参数 " + toDisplayString(showAdvanced.value || workMode.value === "pro" ? "▾" : "▸"), 1),
                                            createBaseVNode("span", _hoisted_57$1, " 日常生产保持默认即可（当前 conf=" + toDisplayString(tsrConf.value) + "，最小尺寸=" + toDisplayString(tsrMinSign.value) + "px） ", 1)
                                        ]),
                                        (showAdvanced.value || workMode.value === 'pro')
                                            ? (openBlock(), createElementBlock("div", _hoisted_58$1, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "link-btn",
                                                    onClick: saveTsrPreset
                                                }, "保存为默认"),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "link-btn",
                                                    onClick: resetTsrParams
                                                }, "恢复推荐值")
                                            ]))
                                            : createCommentVNode("v-if", true)
                                    ]),
                                    (showAdvanced.value || workMode.value === 'pro')
                                        ? (openBlock(), createElementBlock("div", _hoisted_59$1, [
                                            createBaseVNode("div", null, [
                                                createBaseVNode("label", _hoisted_60$1, [
                                                    _cache[84] || (_cache[84] = createTextVNode(" 生成数量上限 ", -1)),
                                                    (tsrMode.value === 'quota')
                                                        ? (openBlock(), createElementBlock("span", _hoisted_61$1, "（按类配额模式下自动汇总禁用）"))
                                                        : createCommentVNode("v-if", true)
                                                ]),
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[27] || (_cache[27] = ($event) => ((tsrLimit).value = $event)),
                                                    type: "number",
                                                    min: "1",
                                                    max: "20000",
                                                    disabled: tsrMode.value === 'quota',
                                                    style: { "width": "100%" }
                                                }, null, 8, _hoisted_62$1), [
                                                    [
                                                        vModelText,
                                                        tsrLimit.value,
                                                        void 0,
                                                        { number: true }
                                                    ]
                                                ])
                                            ]),
                                            createBaseVNode("div", null, [
                                                _cache[85] || (_cache[85] = createBaseVNode("label", { class: "field-label" }, "YOLO 检测置信度阈值 (0.05 ~ 0.95)", -1)),
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[28] || (_cache[28] = ($event) => ((tsrConf).value = $event)),
                                                    type: "number",
                                                    step: "0.05",
                                                    min: "0.05",
                                                    max: "0.95",
                                                    disabled: tsrMode.value === 'quota',
                                                    style: { "width": "100%" }
                                                }, null, 8, _hoisted_63$1), [
                                                    [
                                                        vModelText,
                                                        tsrConf.value,
                                                        void 0,
                                                        { number: true }
                                                    ]
                                                ])
                                            ]),
                                            createBaseVNode("div", null, [
                                                _cache[86] || (_cache[86] = createBaseVNode("label", { class: "field-label" }, "最小可替换标牌短边 (12 ~ 500 px)", -1)),
                                                withDirectives(createBaseVNode("input", {
                                                    "onUpdate:modelValue": _cache[29] || (_cache[29] = ($event) => ((tsrMinSign).value = $event)),
                                                    type: "number",
                                                    min: "12",
                                                    max: "500",
                                                    disabled: tsrMode.value === 'quota',
                                                    style: { "width": "100%" }
                                                }, null, 8, _hoisted_64$1), [
                                                    [
                                                        vModelText,
                                                        tsrMinSign.value,
                                                        void 0,
                                                        { number: true }
                                                    ]
                                                ])
                                            ])
                                        ]))
                                        : createCommentVNode("v-if", true)
                                ])
                            ], 64))
                            : (moduleName.value === 'obj')
                                ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                                    createCommentVNode(" ==================== OBJ 配置与三维场景工作区 (§4) ==================== "),
                                    createCommentVNode(" 快速仿真模式 "),
                                    (workMode.value === 'quick')
                                        ? (openBlock(), createElementBlock("section", _hoisted_65$1, [
                                            createBaseVNode("div", _hoisted_66$1, [
                                                _cache[87] || (_cache[87] = createBaseVNode("h2", null, "② OBJ 目标快速仿真配置", -1)),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "link-btn",
                                                    onClick: _cache[30] || (_cache[30] = ($event) => (workMode.value = 'pro'))
                                                }, " 切换到 BEV 精细场景编辑器 → ")
                                            ]),
                                            createBaseVNode("div", _hoisted_67$1, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: normalizeClass(["strategy-card", { active: objAssetMode.value === 'random' }]),
                                                    onClick: _cache[31] || (_cache[31] = ($event) => (objAssetMode.value = 'random'))
                                                }, [...(_cache[88] || (_cache[88] = [
                                                        createBaseVNode("strong", null, "● 自动精选多目标组合", -1),
                                                        createBaseVNode("span", null, "优先从已校正/生产可用的规范化 3D 素材池自动抽样合成", -1)
                                                    ]))], 2),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: normalizeClass(["strategy-card", { active: objAssetMode.value === 'select' }]),
                                                    onClick: _cache[32] || (_cache[32] = ($event) => (objAssetMode.value = 'select'))
                                                }, [...(_cache[89] || (_cache[89] = [
                                                        createBaseVNode("strong", null, "● 指定单一 3D 素材", -1),
                                                        createBaseVNode("span", null, "选择特定车辆、行人或静态锥桶模型验证该片段渲染融合效果", -1)
                                                    ]))], 2)
                                            ]),
                                            createBaseVNode("div", _hoisted_68$1, [
                                                (objAssetMode.value === 'random')
                                                    ? (openBlock(), createElementBlock("div", _hoisted_69$1, [
                                                        _cache[91] || (_cache[91] = createBaseVNode("label", { class: "field-label" }, "单片段合成目标数 (1 ~ 3)", -1)),
                                                        withDirectives(createBaseVNode("select", {
                                                            "onUpdate:modelValue": _cache[33] || (_cache[33] = ($event) => ((objRandomCount).value = $event)),
                                                            style: { "width": "100%" }
                                                        }, [...(_cache[90] || (_cache[90] = [
                                                                createBaseVNode("option", { value: 1 }, "1 个目标", -1),
                                                                createBaseVNode("option", { value: 2 }, "2 个目标", -1),
                                                                createBaseVNode("option", { value: 3 }, "3 个目标", -1)
                                                            ]))], 512), [
                                                            [
                                                                vModelSelect,
                                                                objRandomCount.value,
                                                                void 0,
                                                                { number: true }
                                                            ]
                                                        ])
                                                    ]))
                                                    : (openBlock(), createElementBlock("div", _hoisted_70$1, [
                                                        _cache[92] || (_cache[92] = createBaseVNode("label", { class: "field-label" }, "选择 3D 素材（自动识别动/静态约束）", -1)),
                                                        withDirectives(createBaseVNode("select", {
                                                            "onUpdate:modelValue": _cache[34] || (_cache[34] = ($event) => ((objSelectedUid).value = $event)),
                                                            style: { "width": "100%" }
                                                        }, [
                                                            (openBlock(true), createElementBlock(Fragment, null, renderList(unref(assetsStore).objFlatAssets, (a) => {
                                                                return (openBlock(), createElementBlock("option", {
                                                                    key: a.uid,
                                                                    value: a.uid
                                                                }, toDisplayString(a.display_name || a.uid) + " (" + toDisplayString(a.motion_group === "static" ? "静态固定" : a.class) + ") ", 9, _hoisted_71$1));
                                                            }), 128))
                                                        ], 512), [
                                                            [vModelSelect, objSelectedUid.value]
                                                        ]),
                                                        createBaseVNode("div", _hoisted_72$1, [
                                                            (openBlock(true), createElementBlock(Fragment, null, renderList(objPickerAssets.value, (a) => {
                                                                return (openBlock(), createElementBlock("button", {
                                                                    key: a.uid,
                                                                    type: "button",
                                                                    class: normalizeClass(["asset-pick-card", { active: objSelectedUid.value === a.uid }]),
                                                                    title: a.display_name || a.uid,
                                                                    onClick: ($event) => (objSelectedUid.value = a.uid)
                                                                }, [
                                                                    createBaseVNode("div", _hoisted_74$1, [
                                                                        createVNode(_sfc_main$2, {
                                                                            src: objAssetThumb(a),
                                                                            label: a.display_name || a.uid
                                                                        }, null, 8, ["src", "label"])
                                                                    ]),
                                                                    createBaseVNode("span", _hoisted_75$1, toDisplayString(a.display_name || a.uid), 1),
                                                                    createBaseVNode("small", _hoisted_76$1, toDisplayString(a.motion_group === "static" ? "静态固定" : a.class), 1)
                                                                ], 10, _hoisted_73$1));
                                                            }), 128))
                                                        ])
                                                    ])),
                                                createBaseVNode("div", null, [
                                                    _cache[94] || (_cache[94] = createBaseVNode("label", { class: "field-label" }, "轨迹生成策略", -1)),
                                                    withDirectives(createBaseVNode("select", {
                                                        "onUpdate:modelValue": _cache[35] || (_cache[35] = ($event) => ((objTrajectory).value = $event)),
                                                        style: { "width": "100%" }
                                                    }, [...(_cache[93] || (_cache[93] = [
                                                            createStaticVNode("<option value=\"follow_road\">沿自车实测道路直行（推荐）</option><option value=\"random\">随机多轨迹组合</option><option value=\"straight\">固定直线推进</option><option value=\"turn\">路口左转</option><option value=\"right\">路口右转</option><option value=\"cross_lr\">行人/非机动车左向右横穿</option>", 6)
                                                        ]))], 512), [
                                                        [vModelSelect, objTrajectory.value]
                                                    ])
                                                ]),
                                                createBaseVNode("div", null, [
                                                    _cache[95] || (_cache[95] = createBaseVNode("label", { class: "field-label" }, "光照融合不透明度强度 (0.5 ~ 2.0)", -1)),
                                                    withDirectives(createBaseVNode("input", {
                                                        "onUpdate:modelValue": _cache[36] || (_cache[36] = ($event) => ((objOpacity).value = $event)),
                                                        type: "number",
                                                        step: "0.1",
                                                        min: "0.5",
                                                        max: "2.0",
                                                        style: { "width": "100%" }
                                                    }, null, 512), [
                                                        [
                                                            vModelText,
                                                            objOpacity.value,
                                                            void 0,
                                                            { number: true }
                                                        ]
                                                    ])
                                                ])
                                            ])
                                        ]))
                                        : (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                            createCommentVNode(" OBJ 精细编辑：三栏专业工作区 (§4.1 ~ §4.4) "),
                                            createBaseVNode("section", _hoisted_77$1, [
                                                createBaseVNode("div", _hoisted_78$1, [
                                                    _cache[97] || (_cache[97] = createBaseVNode("h2", null, "② OBJ 场景精细工作区（目标管理 · 米制 BEV · 运动能力约束）", -1)),
                                                    createBaseVNode("div", _hoisted_79$1, [
                                                        createBaseVNode("div", _hoisted_80$1, [
                                                            createBaseVNode("button", {
                                                                type: "button",
                                                                class: normalizeClass({ active: unref(ui).objLayout === 'split' }),
                                                                onClick: _cache[37] || (_cache[37] = ($event) => (unref(ui).setObjLayout('split')))
                                                            }, " 相机+BEV双栏 ", 2),
                                                            createBaseVNode("button", {
                                                                type: "button",
                                                                class: normalizeClass({ active: unref(ui).objLayout === 'bev_full' }),
                                                                onClick: _cache[38] || (_cache[38] = ($event) => (unref(ui).setObjLayout('bev_full')))
                                                            }, " BEV大视图 ", 2)
                                                        ]),
                                                        createBaseVNode("a", _hoisted_81$1, [
                                                            _cache[96] || (_cache[96] = createTextVNode(" 3D 网格视窗 ", -1)),
                                                            createVNode(_sfc_main$8, {
                                                                name: "external",
                                                                size: 12
                                                            })
                                                        ])
                                                    ])
                                                ]),
                                                createCommentVNode(" 简化分组工具栏 (§4.4) "),
                                                createBaseVNode("div", _hoisted_82$1, [
                                                    createBaseVNode("div", _hoisted_83$1, [
                                                        _cache[98] || (_cache[98] = createBaseVNode("span", { class: "muted" }, "编辑：", -1)),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: normalizeClass(["btn sm", bevTool.value === 'move' ? 'secondary' : 'ghost']),
                                                            onClick: _cache[39] || (_cache[39] = ($event) => (bevTool.value = 'move'))
                                                        }, " 移动 (G) ", 2),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: normalizeClass(["btn sm", bevTool.value === 'rotate' ? 'secondary' : 'ghost']),
                                                            onClick: _cache[40] || (_cache[40] = ($event) => (bevTool.value = 'rotate'))
                                                        }, " 朝向旋转 (R) ", 2),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm ghost",
                                                            disabled: !activeObjTarget.value,
                                                            onClick: _cache[41] || (_cache[41] = ($event) => (activeObjTarget.value && duplicateObjTarget(activeObjTarget.value)))
                                                        }, " 复制 (Ctrl+D) ", 8, _hoisted_84$1)
                                                    ]),
                                                    createBaseVNode("div", _hoisted_85$1, [
                                                        _cache[99] || (_cache[99] = createBaseVNode("span", { class: "muted" }, "显示：", -1)),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: normalizeClass(["chip-btn", { active: showBev3dBox.value }]),
                                                            onClick: _cache[42] || (_cache[42] = ($event) => (showBev3dBox.value = !showBev3dBox.value))
                                                        }, " 3D 包围盒 (B) ", 2),
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: normalizeClass(["chip-btn", { active: showBevPlan.value }]),
                                                            onClick: _cache[43] || (_cache[43] = ($event) => (showBevPlan.value = !showBevPlan.value))
                                                        }, " 规划轨迹线 ", 2)
                                                    ]),
                                                    createBaseVNode("div", _hoisted_86$1, [
                                                        createBaseVNode("button", {
                                                            type: "button",
                                                            class: "btn sm secondary",
                                                            disabled: preflightChecking.value,
                                                            onClick: runObjPreflight
                                                        }, toDisplayString(preflightChecking.value ? "点云预检中…" : "碰撞与接地预检"), 9, _hoisted_87$1)
                                                    ])
                                                ]),
                                                (preflightMsg.value)
                                                    ? (openBlock(), createElementBlock("div", {
                                                        key: 0,
                                                        class: normalizeClass(["alert-box", preflightOk.value ? 'info' : 'danger'])
                                                    }, [
                                                        createVNode(_sfc_main$8, {
                                                            name: preflightOk.value ? 'check' : 'alert',
                                                            size: 15
                                                        }, null, 8, ["name"]),
                                                        createBaseVNode("span", null, toDisplayString(preflightMsg.value), 1)
                                                    ], 2))
                                                    : createCommentVNode("v-if", true),
                                                createBaseVNode("div", _hoisted_88$1, [
                                                    createCommentVNode(" 左栏：场景目标管理器 (§4.2) "),
                                                    createBaseVNode("div", _hoisted_89$1, [
                                                        createBaseVNode("div", _hoisted_90$1, [
                                                            createBaseVNode("strong", _hoisted_91$1, "场景目标 (" + toDisplayString(objTargets.value.length) + "/6)", 1),
                                                            createBaseVNode("button", {
                                                                type: "button",
                                                                class: "btn sm secondary",
                                                                onClick: _cache[44] || (_cache[44] = ($event) => (addObjTarget()))
                                                            }, [
                                                                createVNode(_sfc_main$8, {
                                                                    name: "plus",
                                                                    size: 13
                                                                }),
                                                                _cache[100] || (_cache[100] = createTextVNode(" 添加 ", -1))
                                                            ])
                                                        ]),
                                                        createBaseVNode("div", _hoisted_92$1, [
                                                            (openBlock(true), createElementBlock(Fragment, null, renderList(objTargets.value, (t, i) => {
                                                                return (openBlock(), createElementBlock("div", {
                                                                    key: t.id,
                                                                    class: normalizeClass(["obj-target-item", { active: activeTargetId.value === t.id }]),
                                                                    onClick: ($event) => (activeTargetId.value = t.id)
                                                                }, [
                                                                    createBaseVNode("div", _hoisted_94$1, [
                                                                        createBaseVNode("div", _hoisted_95$1, [
                                                                            createBaseVNode("span", _hoisted_96$1, toDisplayString(String(i + 1).padStart(2, "0")), 1),
                                                                            createBaseVNode("strong", _hoisted_97$1, toDisplayString(t.name), 1)
                                                                        ]),
                                                                        createBaseVNode("div", _hoisted_98$1, toDisplayString(t.motionGroup === "static" ? "静态 · 世界坐标固定" : `动态 · ${t.speedKmh} km/h`) + " · X=" + toDisplayString(t.x) + "m ", 1)
                                                                    ]),
                                                                    createBaseVNode("div", _hoisted_99$1, [
                                                                        createBaseVNode("button", {
                                                                            type: "button",
                                                                            class: "icon-btn",
                                                                            title: t.visible ? '隐藏目标' : '显示目标',
                                                                            onClick: withModifiers(($event) => (t.visible = !t.visible), ["stop"])
                                                                        }, [
                                                                            createVNode(_sfc_main$8, {
                                                                                name: t.visible ? 'eye' : 'eye-off',
                                                                                size: 13
                                                                            }, null, 8, ["name"])
                                                                        ], 8, _hoisted_100$1),
                                                                        createBaseVNode("button", {
                                                                            type: "button",
                                                                            class: "icon-btn",
                                                                            title: "删除目标",
                                                                            onClick: withModifiers(($event) => (removeObjTarget(t.id)), ["stop"])
                                                                        }, [
                                                                            createVNode(_sfc_main$8, {
                                                                                name: "trash",
                                                                                size: 13
                                                                            })
                                                                        ], 8, _hoisted_101$1)
                                                                    ])
                                                                ], 10, _hoisted_93$1));
                                                            }), 128))
                                                        ])
                                                    ]),
                                                    createCommentVNode(" 中栏：前视相机投影示意 + 米制 BEV 俯视图 "),
                                                    createBaseVNode("div", {
                                                        class: normalizeClass(["bev-stage-grid", unref(ui).objLayout])
                                                    }, [
                                                        (unref(ui).objLayout === 'split')
                                                            ? (openBlock(), createElementBlock("div", _hoisted_102$1, [
                                                                createBaseVNode("figure", _hoisted_103$1, [
                                                                    createBaseVNode("figcaption", null, [
                                                                        _cache[101] || (_cache[101] = createBaseVNode("span", null, "实拍相机画面 · 目标投影预览", -1)),
                                                                        createBaseVNode("div", _hoisted_104$1, [
                                                                            createBaseVNode("button", {
                                                                                type: "button",
                                                                                class: "chip-btn",
                                                                                disabled: objPreviewLoading.value,
                                                                                onClick: previewObjTimeline
                                                                            }, toDisplayString(objPreviewLoading.value ? "计算中…" : "预览全轨迹"), 9, _hoisted_105$1),
                                                                            createBaseVNode("button", {
                                                                                type: "button",
                                                                                class: "chip-btn",
                                                                                disabled: objSuggesting.value,
                                                                                onClick: recommendObjRoutes
                                                                            }, toDisplayString(objSuggesting.value ? "分析中…" : "推荐路线"), 9, _hoisted_106$1),
                                                                            createBaseVNode("button", {
                                                                                type: "button",
                                                                                class: "chip-btn",
                                                                                disabled: !activeObjTarget.value,
                                                                                onClick: roadAlignObj
                                                                            }, " 沿路对齐 ", 8, _hoisted_107$1),
                                                                            createBaseVNode("button", {
                                                                                type: "button",
                                                                                class: "chip-btn",
                                                                                disabled: submitting.value || !canSubmit.value,
                                                                                title: "提交 1 帧正式渲染，将真实 3D 素材合成到实拍画面并显示在此",
                                                                                onClick: _cache[45] || (_cache[45] = ($event) => (submitSimulation(true)))
                                                                            }, toDisplayString(submitting.value ? "渲染中…" : "渲染正式首帧"), 9, _hoisted_108$1),
                                                                            (objRenderPreviewUrl.value || objRenderPreviewPending.value || objRenderPreviewLoading.value || objRenderPreviewError.value)
                                                                                ? (openBlock(), createElementBlock("button", {
                                                                                    key: 0,
                                                                                    type: "button",
                                                                                    class: "chip-btn",
                                                                                    onClick: _cache[46] || (_cache[46] = ($event) => { objRenderPreviewUrl.value = ''; objRenderPreviewPending.value = false; objRenderPreviewLoading.value = false; objRenderPreviewError.value = ''; })
                                                                                }, " 返回线框预览 "))
                                                                                : createCommentVNode("v-if", true),
                                                                            (objPreview.value && (objPreview.value.stems || []).length)
                                                                                ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                                                                    createBaseVNode("button", {
                                                                                        type: "button",
                                                                                        class: "chip-btn",
                                                                                        onClick: toggleObjPreviewPlay
                                                                                    }, toDisplayString(objPreviewPlaying.value ? "暂停" : "播放"), 1),
                                                                                    createBaseVNode("input", {
                                                                                        type: "range",
                                                                                        min: "0",
                                                                                        max: Math.max(0, (objPreview.value.stems || []).length - 1),
                                                                                        value: objPreviewFrame.value,
                                                                                        style: { "width": "110px" },
                                                                                        onInput: onObjPreviewSeek
                                                                                    }, null, 40, _hoisted_109$1),
                                                                                    createBaseVNode("span", _hoisted_110$1, toDisplayString(objPreviewFrame.value + 1) + "/" + toDisplayString((objPreview.value.stems || []).length), 1)
                                                                                ], 64))
                                                                                : createCommentVNode("v-if", true),
                                                                            createBaseVNode("span", _hoisted_111$1, toDisplayString(cameraScene.value?.camera?.name || checkResult.value?.camera || "cam_front"), 1)
                                                                        ])
                                                                    ]),
                                                                    createBaseVNode("div", _hoisted_112$1, [
                                                                        (objRenderPreviewUrl.value)
                                                                            ? (openBlock(), createElementBlock("img", {
                                                                                key: 0,
                                                                                src: objRenderPreviewUrl.value,
                                                                                alt: "正式效果首帧预览",
                                                                                draggable: "false"
                                                                            }, null, 8, _hoisted_113$1))
                                                                            : (cameraScene.value?.image)
                                                                                ? (openBlock(), createElementBlock("img", {
                                                                                    key: 1,
                                                                                    src: cameraScene.value.image,
                                                                                    alt: "实拍首帧",
                                                                                    draggable: "false"
                                                                                }, null, 8, _hoisted_114$1))
                                                                                : createCommentVNode("v-if", true),
                                                                        (cameraScene.value?.image && !objRenderPreviewUrl.value)
                                                                            ? (openBlock(), createElementBlock("svg", {
                                                                                key: 2,
                                                                                viewBox: `0 0 ${cameraScene.value.width || 1280} ${cameraScene.value.height || 720}`,
                                                                                preserveAspectRatio: "xMidYMid meet"
                                                                            }, [
                                                                                (openBlock(true), createElementBlock(Fragment, null, renderList(objCameraProjection.value, (p) => {
                                                                                    return (openBlock(), createElementBlock("g", {
                                                                                        key: 'proj_' + p.id,
                                                                                        onClick: ($event) => (activeTargetId.value = p.id),
                                                                                        style: { "cursor": "pointer" }
                                                                                    }, [
                                                                                        (openBlock(), createElementBlock(Fragment, null, renderList(OBJ_BOX_EDGES, (ed, ei) => {
                                                                                            return (openBlock(), createElementBlock(Fragment, { key: ei }, [
                                                                                                (p.points[ed[0]] && p.points[ed[1]])
                                                                                                    ? (openBlock(), createElementBlock("line", {
                                                                                                        key: 0,
                                                                                                        x1: p.points[ed[0]].x,
                                                                                                        y1: p.points[ed[0]].y,
                                                                                                        x2: p.points[ed[1]].x,
                                                                                                        y2: p.points[ed[1]].y,
                                                                                                        stroke: p.collision ? '#F06067' : p.active ? '#48AFFF' : '#A855F7',
                                                                                                        "stroke-width": p.active ? 2.4 : 1.6,
                                                                                                        "stroke-linecap": "round"
                                                                                                    }, null, 8, _hoisted_117$1))
                                                                                                    : createCommentVNode("v-if", true)
                                                                                            ], 64));
                                                                                        }), 64))
                                                                                    ], 8, _hoisted_116$1));
                                                                                }), 128))
                                                                            ], 8, _hoisted_115$1))
                                                                            : createCommentVNode("v-if", true),
                                                                        (objRenderPreviewPending.value || objRenderPreviewLoading.value)
                                                                            ? (openBlock(), createElementBlock("div", _hoisted_118$1, " 3D 素材正式渲染中，完成后在此显示合成首帧… "))
                                                                            : (objRenderPreviewError.value)
                                                                                ? (openBlock(), createElementBlock("div", _hoisted_119$1, toDisplayString(objRenderPreviewError.value), 1))
                                                                                : (objSceneLoading.value)
                                                                                    ? (openBlock(), createElementBlock("div", _hoisted_120, "加载实拍场景中…"))
                                                                                    : (objSceneError.value)
                                                                                        ? (openBlock(), createElementBlock("div", _hoisted_121, toDisplayString(objSceneError.value), 1))
                                                                                        : (objPreviewError.value)
                                                                                            ? (openBlock(), createElementBlock("div", _hoisted_122, toDisplayString(objPreviewError.value), 1))
                                                                                            : (!cameraScene.value?.image)
                                                                                                ? (openBlock(), createElementBlock("div", _hoisted_123, " 在①数据来源点击「检查数据」后，显示实拍首帧与目标投影 "))
                                                                                                : createCommentVNode("v-if", true)
                                                                    ]),
                                                                    (objPreview.value)
                                                                        ? (openBlock(), createElementBlock("div", _hoisted_124, [
                                                                            createTextVNode(" 全轨迹：" + toDisplayString((objPreview.value.stems || []).length) + " 帧 · 事件 " + toDisplayString((objPreview.value.events || []).length) + " ", 1),
                                                                            (objPreview.value.blocked)
                                                                                ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                                                                    createTextVNode(" · 存在碰撞，请调整后再提交")
                                                                                ], 64))
                                                                                : createCommentVNode("v-if", true)
                                                                        ]))
                                                                        : createCommentVNode("v-if", true),
                                                                    (objSuggestMsg.value || objSuggestions.value.length)
                                                                        ? (openBlock(), createElementBlock("div", _hoisted_125, [
                                                                            createBaseVNode("div", _hoisted_126, toDisplayString(objSuggestMsg.value), 1),
                                                                            (openBlock(true), createElementBlock(Fragment, null, renderList(objSuggestions.value, (s, si) => {
                                                                                return (openBlock(), createElementBlock("div", {
                                                                                    key: si,
                                                                                    class: "obj-suggest-row"
                                                                                }, [
                                                                                    createBaseVNode("span", null, toDisplayString(s.title || "建议") + "：" + toDisplayString(s.message || ""), 1),
                                                                                    createBaseVNode("button", {
                                                                                        type: "button",
                                                                                        class: "chip-btn",
                                                                                        onClick: ($event) => (applyObjSuggestion(s))
                                                                                    }, "应用并预览", 8, _hoisted_127)
                                                                                ]));
                                                                            }), 128))
                                                                        ]))
                                                                        : createCommentVNode("v-if", true),
                                                                    (objPreview.value && (objPreview.value.events || []).length)
                                                                        ? (openBlock(), createElementBlock("div", _hoisted_128, [
                                                                            _cache[102] || (_cache[102] = createBaseVNode("span", {
                                                                                class: "muted",
                                                                                style: { "font-size": "11px" }
                                                                            }, "事件定位：", -1)),
                                                                            (openBlock(true), createElementBlock(Fragment, null, renderList((objPreview.value.events || []).slice(0, 40), (ev, ei) => {
                                                                                return (openBlock(), createElementBlock("button", {
                                                                                    key: ei,
                                                                                    type: "button",
                                                                                    class: "chip-btn",
                                                                                    style: { "margin": "2px" },
                                                                                    onClick: ($event) => (seekObjPreviewEvent(ev))
                                                                                }, " 第" + toDisplayString(Number(ev.frame ?? 0) + 1) + "帧 ", 9, _hoisted_129));
                                                                            }), 128))
                                                                        ]))
                                                                        : createCommentVNode("v-if", true)
                                                                ])
                                                            ]))
                                                            : createCommentVNode("v-if", true),
                                                        createCommentVNode(" 交互式米制 BEV 俯视图 "),
                                                        createBaseVNode("div", _hoisted_130, [
                                                            createBaseVNode("figure", _hoisted_131, [
                                                                createBaseVNode("figcaption", null, [
                                                                    _cache[103] || (_cache[103] = createBaseVNode("span", null, "BEV 俯视图（拖拽目标调整世界坐标）", -1)),
                                                                    createBaseVNode("div", _hoisted_132, [
                                                                        createBaseVNode("button", {
                                                                            type: "button",
                                                                            class: "chip-btn",
                                                                            onClick: _cache[47] || (_cache[47] = ($event) => (bevZoom.value = Math.max(0.5, Number((bevZoom.value - 0.25).toFixed(2)))))
                                                                        }, "−"),
                                                                        createBaseVNode("span", _hoisted_133, toDisplayString(Math.round(bevZoom.value * 100)) + "%", 1),
                                                                        createBaseVNode("button", {
                                                                            type: "button",
                                                                            class: "chip-btn",
                                                                            onClick: _cache[48] || (_cache[48] = ($event) => (bevZoom.value = Math.min(2, Number((bevZoom.value + 0.25).toFixed(2)))))
                                                                        }, "+")
                                                                    ])
                                                                ]),
                                                                createCommentVNode("v-if", true),
                                                                createBaseVNode("div", {
                                                                    ref_key: "objBevHost",
                                                                    ref: objBevHost,
                                                                    "data-placement-workspace": "",
                                                                    class: "obj-bev3d-host"
                                                                }, null, 512)
                                                            ])
                                                        ])
                                                    ], 2),
                                                    createCommentVNode(" 右栏：目标属性与运动能力约束面板 (§4.3) "),
                                                    createBaseVNode("div", _hoisted_147, [
                                                        _cache[121] || (_cache[121] = createBaseVNode("strong", { style: { "font-size": "13px", "display": "block", "margin-bottom": "10px" } }, "目标属性与运动约束", -1)),
                                                        (!activeObjTarget.value)
                                                            ? (openBlock(), createElementBlock("div", _hoisted_148, "请在左侧或 BEV 中选中目标"))
                                                            : (openBlock(), createElementBlock("div", _hoisted_149, [
                                                                createBaseVNode("div", null, [
                                                                    _cache[111] || (_cache[111] = createBaseVNode("label", { class: "field-label" }, "3D 素材模型", -1)),
                                                                    createBaseVNode("select", {
                                                                        value: activeObjTarget.value.uid,
                                                                        style: { "width": "100%" },
                                                                        onChange: _cache[49] || (_cache[49] = ($event) => (changeTargetAsset(activeObjTarget.value, $event.target.value)))
                                                                    }, [
                                                                        (openBlock(true), createElementBlock(Fragment, null, renderList(unref(assetsStore).objFlatAssets, (a) => {
                                                                            return (openBlock(), createElementBlock("option", {
                                                                                key: a.uid,
                                                                                value: a.uid
                                                                            }, toDisplayString(a.display_name || a.uid), 9, _hoisted_151));
                                                                        }), 128))
                                                                    ], 40, _hoisted_150),
                                                                    createBaseVNode("div", _hoisted_152, [
                                                                        createBaseVNode("div", _hoisted_153, [
                                                                            createVNode(_sfc_main$2, {
                                                                                src: objAssetThumb(activeObjTarget.value),
                                                                                label: activeObjTarget.value.name
                                                                            }, null, 8, ["src", "label"])
                                                                        ]),
                                                                        createBaseVNode("div", _hoisted_154, [
                                                                            createBaseVNode("strong", _hoisted_155, toDisplayString(activeObjTarget.value.name), 1),
                                                                            createBaseVNode("span", _hoisted_156, toDisplayString(activeObjTarget.value.category) + " · " + toDisplayString(activeObjTarget.value.motionGroup === "static" ? "静态固定" : "动态目标"), 1)
                                                                        ])
                                                                    ]),
                                                                    createBaseVNode("div", _hoisted_157, [
                                                                        (openBlock(true), createElementBlock(Fragment, null, renderList(objPickerAssets.value, (a) => {
                                                                            return (openBlock(), createElementBlock("button", {
                                                                                key: 'pro_' + a.uid,
                                                                                type: "button",
                                                                                class: normalizeClass(["asset-pick-card", { active: activeObjTarget.value.uid === a.uid }]),
                                                                                title: a.display_name || a.uid,
                                                                                onClick: ($event) => (changeTargetAsset(activeObjTarget.value, a.uid))
                                                                            }, [
                                                                                createBaseVNode("div", _hoisted_159, [
                                                                                    createVNode(_sfc_main$2, {
                                                                                        src: objAssetThumb(a),
                                                                                        label: a.display_name || a.uid
                                                                                    }, null, 8, ["src", "label"])
                                                                                ]),
                                                                                createBaseVNode("span", _hoisted_160, toDisplayString(a.display_name || a.uid), 1)
                                                                            ], 10, _hoisted_158));
                                                                        }), 128))
                                                                    ])
                                                                ]),
                                                                createBaseVNode("div", _hoisted_161, [
                                                                    createBaseVNode("span", {
                                                                        class: normalizeClass(["badge", activeObjTarget.value.motionGroup === 'static' ? 'warn' : 'info'])
                                                                    }, toDisplayString(activeObjTarget.value.motionGroup === "static" ? "静态障碍物" : "动态目标"), 3),
                                                                    (activeObjTarget.value.wheelCount)
                                                                        ? (openBlock(), createElementBlock("span", _hoisted_162, " 轮转 " + toDisplayString(activeObjTarget.value.wheelCount) + "轮 ", 1))
                                                                        : createCommentVNode("v-if", true),
                                                                    (activeObjTarget.value.poseCycle)
                                                                        ? (openBlock(), createElementBlock("span", _hoisted_163, "支持步态"))
                                                                        : createCommentVNode("v-if", true),
                                                                    (activeObjTarget.value.fixedPose)
                                                                        ? (openBlock(), createElementBlock("span", _hoisted_164, "真人扫描固定姿态"))
                                                                        : createCommentVNode("v-if", true)
                                                                ]),
                                                                createBaseVNode("div", _hoisted_165, " 几何尺寸：" + toDisplayString(activeObjTarget.value.lwh.map((v) => Number(v).toFixed(2)).join(" × ")) + " m ", 1),
                                                                createBaseVNode("div", _hoisted_166, [
                                                                    createBaseVNode("div", null, [
                                                                        _cache[112] || (_cache[112] = createBaseVNode("label", { class: "field-label" }, "纵向距离 X (m)", -1)),
                                                                        withDirectives(createBaseVNode("input", {
                                                                            "onUpdate:modelValue": _cache[50] || (_cache[50] = ($event) => ((activeObjTarget.value.x) = $event)),
                                                                            type: "number",
                                                                            min: "2",
                                                                            max: "200",
                                                                            step: "0.5",
                                                                            style: { "width": "100%" }
                                                                        }, null, 512), [
                                                                            [
                                                                                vModelText,
                                                                                activeObjTarget.value.x,
                                                                                void 0,
                                                                                { number: true }
                                                                            ]
                                                                        ])
                                                                    ]),
                                                                    createBaseVNode("div", null, [
                                                                        _cache[113] || (_cache[113] = createBaseVNode("label", { class: "field-label" }, "横向偏移 Y (m)", -1)),
                                                                        withDirectives(createBaseVNode("input", {
                                                                            "onUpdate:modelValue": _cache[51] || (_cache[51] = ($event) => ((activeObjTarget.value.y) = $event)),
                                                                            type: "number",
                                                                            min: "-25",
                                                                            max: "25",
                                                                            step: "0.5",
                                                                            style: { "width": "100%" }
                                                                        }, null, 512), [
                                                                            [
                                                                                vModelText,
                                                                                activeObjTarget.value.y,
                                                                                void 0,
                                                                                { number: true }
                                                                            ]
                                                                        ])
                                                                    ]),
                                                                    createBaseVNode("div", null, [
                                                                        _cache[114] || (_cache[114] = createBaseVNode("label", { class: "field-label" }, "航向角 Yaw (°)", -1)),
                                                                        withDirectives(createBaseVNode("input", {
                                                                            "onUpdate:modelValue": _cache[52] || (_cache[52] = ($event) => ((activeObjTarget.value.yaw) = $event)),
                                                                            type: "number",
                                                                            min: "-180",
                                                                            max: "180",
                                                                            style: { "width": "100%" }
                                                                        }, null, 512), [
                                                                            [
                                                                                vModelText,
                                                                                activeObjTarget.value.yaw,
                                                                                void 0,
                                                                                { number: true }
                                                                            ]
                                                                        ])
                                                                    ]),
                                                                    createBaseVNode("div", null, [
                                                                        _cache[115] || (_cache[115] = createBaseVNode("label", { class: "field-label" }, " 目标速度 (km/h) ", -1)),
                                                                        withDirectives(createBaseVNode("input", {
                                                                            "onUpdate:modelValue": _cache[53] || (_cache[53] = ($event) => ((activeObjTarget.value.speedKmh) = $event)),
                                                                            type: "number",
                                                                            min: "0",
                                                                            max: "140",
                                                                            disabled: activeObjTarget.value.motionGroup === 'static',
                                                                            style: { "width": "100%" }
                                                                        }, null, 8, _hoisted_167), [
                                                                            [
                                                                                vModelText,
                                                                                activeObjTarget.value.speedKmh,
                                                                                void 0,
                                                                                { number: true }
                                                                            ]
                                                                        ])
                                                                    ])
                                                                ]),
                                                                createCommentVNode(" 运动能力约束提示 (§4.3) "),
                                                                (activeObjTarget.value.motionGroup === 'static')
                                                                    ? (openBlock(), createElementBlock("div", _hoisted_168, " 静态障碍物已自动锁定在世界坐标系 (0 km/h)，自车驶过时产生真实相对透视运动。 "))
                                                                    : (activeObjTarget.value.fixedPose && activeObjTarget.value.speedKmh > 0)
                                                                        ? (openBlock(), createElementBlock("div", _hoisted_169, " 当前素材为固定姿态扫描模型（无骨骼步态），移动时将产生刚体滑行，建议设为 0 km/h 或切换带步态素材。 "))
                                                                        : createCommentVNode("v-if", true),
                                                                (activeObjTarget.value.motionGroup === 'dynamic')
                                                                    ? (openBlock(), createElementBlock("div", _hoisted_170, [
                                                                        createBaseVNode("div", null, [
                                                                            _cache[117] || (_cache[117] = createBaseVNode("label", { class: "field-label" }, "路线参考系", -1)),
                                                                            withDirectives(createBaseVNode("select", {
                                                                                "onUpdate:modelValue": _cache[54] || (_cache[54] = ($event) => ((activeObjTarget.value.routeRef) = $event)),
                                                                                style: { "width": "100%" }
                                                                            }, [...(_cache[116] || (_cache[116] = [
                                                                                    createBaseVNode("option", { value: "road" }, "沿道路曲率", -1),
                                                                                    createBaseVNode("option", { value: "world" }, "世界系直线", -1)
                                                                                ]))], 512), [
                                                                                [vModelSelect, activeObjTarget.value.routeRef]
                                                                            ])
                                                                        ]),
                                                                        createBaseVNode("div", null, [
                                                                            _cache[119] || (_cache[119] = createBaseVNode("label", { class: "field-label" }, "速度基准", -1)),
                                                                            withDirectives(createBaseVNode("select", {
                                                                                "onUpdate:modelValue": _cache[55] || (_cache[55] = ($event) => ((activeObjTarget.value.speedMode) = $event)),
                                                                                style: { "width": "100%" }
                                                                            }, [...(_cache[118] || (_cache[118] = [
                                                                                    createBaseVNode("option", { value: "relative" }, "相对自车", -1),
                                                                                    createBaseVNode("option", { value: "absolute" }, "世界绝对速度", -1)
                                                                                ]))], 512), [
                                                                                [vModelSelect, activeObjTarget.value.speedMode]
                                                                            ])
                                                                        ])
                                                                    ]))
                                                                    : createCommentVNode("v-if", true),
                                                                createBaseVNode("label", _hoisted_171, [
                                                                    withDirectives(createBaseVNode("input", {
                                                                        "onUpdate:modelValue": _cache[56] || (_cache[56] = ($event) => ((activeObjTarget.value.locked) = $event)),
                                                                        type: "checkbox"
                                                                    }, null, 512), [
                                                                        [vModelCheckbox, activeObjTarget.value.locked]
                                                                    ]),
                                                                    _cache[120] || (_cache[120] = createTextVNode(" 锁定该目标平面坐标防误拖 ", -1))
                                                                ])
                                                            ]))
                                                    ])
                                                ])
                                            ])
                                        ], 2112))
                                ], 64))
                                : (openBlock(), createElementBlock(Fragment, { key: 3 }, [
                                    createCommentVNode(" ==================== GND 标线仿真配置 (§5) ==================== "),
                                    createBaseVNode("section", _hoisted_172, [
                                        createBaseVNode("div", _hoisted_173, [
                                            _cache[122] || (_cache[122] = createBaseVNode("h2", null, "② 标线处理方式与素材", -1)),
                                            createBaseVNode("span", _hoisted_174, "算法版本 GND v" + toDisplayString(unref(ui).versions.gnd) + " · KISS-ICP 世界系路面贴合", 1)
                                        ]),
                                        createBaseVNode("div", _hoisted_175, [
                                            createBaseVNode("button", {
                                                type: "button",
                                                class: normalizeClass(["strategy-card", { active: gndMarkingMode.value === 'replace' }]),
                                                onClick: _cache[57] || (_cache[57] = ($event) => (gndMarkingMode.value = 'replace'))
                                            }, [...(_cache[123] || (_cache[123] = [
                                                    createBaseVNode("strong", null, "● 擦除原标线并重绘", -1),
                                                    createBaseVNode("span", null, "时序路面修复擦除原有旧标线后投影新标线，自动保护自车引擎盖区域", -1)
                                                ]))], 2),
                                            createBaseVNode("button", {
                                                type: "button",
                                                class: normalizeClass(["strategy-card", { active: gndMarkingMode.value === 'add' }]),
                                                onClick: _cache[58] || (_cache[58] = ($event) => (gndMarkingMode.value = 'add'))
                                            }, [...(_cache[124] || (_cache[124] = [
                                                    createBaseVNode("strong", null, "● 保留原标线并叠加", -1),
                                                    createBaseVNode("span", null, "在不擦除原路面的前提下叠加绘制指定标线材质", -1)
                                                ]))], 2)
                                        ]),
                                        _cache[129] || (_cache[129] = createBaseVNode("label", { class: "field-label" }, "标线素材（仅启用当前渲染引擎已验证通过的素材）", -1)),
                                        createBaseVNode("div", _hoisted_176, [
                                            (openBlock(true), createElementBlock(Fragment, null, renderList(unref(assetsStore).gndAssets, (m) => {
                                                return (openBlock(), createElementBlock("button", {
                                                    key: m.key,
                                                    type: "button",
                                                    class: normalizeClass(["gnd-mat-card", { active: gndMaterial.value === m.key }]),
                                                    disabled: !m.supported_clip,
                                                    onClick: ($event) => (gndMaterial.value = m.key)
                                                }, [
                                                    createBaseVNode("div", _hoisted_178, [
                                                        createVNode(_sfc_main$2, {
                                                            src: m.thumb,
                                                            label: m.label_zh,
                                                            fit: "cover"
                                                        }, null, 8, ["src", "label"])
                                                    ]),
                                                    createBaseVNode("div", _hoisted_179, [
                                                        createBaseVNode("strong", _hoisted_180, toDisplayString(m.label_zh), 1),
                                                        createBaseVNode("span", _hoisted_181, toDisplayString(m.supported_clip ? `${m.color} · ${m.pattern}` : "待后续引擎开放"), 1)
                                                    ])
                                                ], 10, _hoisted_177));
                                            }), 128))
                                        ]),
                                        createBaseVNode("div", _hoisted_182, [
                                            createBaseVNode("div", null, [
                                                _cache[125] || (_cache[125] = createBaseVNode("label", { class: "field-label" }, "车道数量 (1 ~ 5)", -1)),
                                                withDirectives(createBaseVNode("select", {
                                                    "onUpdate:modelValue": _cache[59] || (_cache[59] = ($event) => ((gndLanes).value = $event)),
                                                    style: { "width": "100%" }
                                                }, [
                                                    (openBlock(), createElementBlock(Fragment, null, renderList([1, 2, 3, 4, 5], (n) => {
                                                        return createBaseVNode("option", {
                                                            key: n,
                                                            value: n
                                                        }, toDisplayString(n) + " 车道", 9, _hoisted_183);
                                                    }), 64))
                                                ], 512), [
                                                    [
                                                        vModelSelect,
                                                        gndLanes.value,
                                                        void 0,
                                                        { number: true }
                                                    ]
                                                ])
                                            ]),
                                            createBaseVNode("div", null, [
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "link-btn",
                                                    onClick: _cache[60] || (_cache[60] = ($event) => (showGndAdv.value = !showGndAdv.value))
                                                }, toDisplayString(showGndAdv.value ? "收起" : "展开") + "高级设置（虚线周期 / 停止线） ", 1)
                                            ])
                                        ]),
                                        (showGndAdv.value)
                                            ? (openBlock(), createElementBlock("div", _hoisted_184, [
                                                createBaseVNode("div", null, [
                                                    _cache[126] || (_cache[126] = createBaseVNode("label", { class: "field-label" }, "虚线间距微调 (0 为标准国标周期)", -1)),
                                                    withDirectives(createBaseVNode("input", {
                                                        "onUpdate:modelValue": _cache[61] || (_cache[61] = ($event) => ((gndDash).value = $event)),
                                                        type: "number",
                                                        min: "0",
                                                        max: "50",
                                                        style: { "width": "100%" }
                                                    }, null, 512), [
                                                        [
                                                            vModelText,
                                                            gndDash.value,
                                                            void 0,
                                                            { number: true }
                                                        ]
                                                    ])
                                                ]),
                                                createBaseVNode("div", null, [
                                                    _cache[128] || (_cache[128] = createBaseVNode("label", { class: "field-label" }, "附加停止线 (0 关闭 / 1 开启)", -1)),
                                                    withDirectives(createBaseVNode("select", {
                                                        "onUpdate:modelValue": _cache[62] || (_cache[62] = ($event) => ((gndStop).value = $event)),
                                                        style: { "width": "100%" }
                                                    }, [...(_cache[127] || (_cache[127] = [
                                                            createBaseVNode("option", { value: 0 }, "不绘制附加停止线", -1),
                                                            createBaseVNode("option", { value: 1 }, "在路口末端绘制停止线", -1)
                                                        ]))], 512), [
                                                        [
                                                            vModelSelect,
                                                            gndStop.value,
                                                            void 0,
                                                            { number: true }
                                                        ]
                                                    ])
                                                ])
                                            ]))
                                            : createCommentVNode("v-if", true)
                                    ]),
                                    createCommentVNode(" GND 专属检查能力 (§5) "),
                                    createBaseVNode("section", _hoisted_185, [
                                        _cache[130] || (_cache[130] = createBaseVNode("h2", null, "③ GND 专属几何与遮挡质检项", -1)),
                                        createBaseVNode("div", _hoisted_186, [
                                            (openBlock(), createElementBlock(Fragment, null, renderList(gndCheckItems, (chk) => {
                                                return createBaseVNode("div", {
                                                    key: chk.name,
                                                    style: { "display": "flex", "align-items": "center", "justify-content": "space-between", "padding": "8px 10px", "background": "var(--input)", "border": "1px solid var(--border-subtle)", "border-radius": "6px", "font-size": "12px" }
                                                }, [
                                                    createBaseVNode("span", null, toDisplayString(chk.name), 1),
                                                    createBaseVNode("span", {
                                                        class: normalizeClass(["badge", chk.mode.includes('人工') ? 'warn' : 'success'])
                                                    }, toDisplayString(chk.mode), 3)
                                                ]);
                                            }), 64))
                                        ])
                                    ])
                                ], 64))
                    ]),
                    createCommentVNode(" 右侧常驻就绪检查与提交栏 (§2.1) "),
                    createBaseVNode("aside", _hoisted_187, [
                        createBaseVNode("section", _hoisted_188, [
                            _cache[131] || (_cache[131] = createBaseVNode("h2", null, "任务提交", -1)),
                            (submitError.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_189, [
                                    createVNode(_sfc_main$8, {
                                        name: "alert",
                                        size: 15
                                    }),
                                    createBaseVNode("span", null, toDisplayString(submitError.value), 1)
                                ]))
                                : createCommentVNode("v-if", true),
                            createBaseVNode("div", _hoisted_190, [
                                createBaseVNode("button", {
                                    type: "button",
                                    class: "btn",
                                    style: { "width": "100%", "height": "40px", "font-size": "14px" },
                                    disabled: !canSubmit.value,
                                    onClick: _cache[63] || (_cache[63] = ($event) => (submitSimulation(false)))
                                }, [
                                    createVNode(_sfc_main$8, {
                                        name: "play",
                                        size: 14
                                    }),
                                    createBaseVNode("span", null, toDisplayString(submitting.value ? "运行中…" : "开始仿真"), 1)
                                ], 8, _hoisted_191),
                                (moduleName.value === 'obj')
                                    ? (openBlock(), createElementBlock("button", {
                                        key: 0,
                                        type: "button",
                                        class: "btn secondary",
                                        style: { "width": "100%" },
                                        disabled: !canSubmit.value,
                                        onClick: _cache[64] || (_cache[64] = ($event) => (submitSimulation(true)))
                                    }, " 首帧预览 ", 8, _hoisted_192))
                                    : createCommentVNode("v-if", true)
                            ])
                        ]),
                        createCommentVNode(" 实时提交进度跟踪卡 "),
                        (activeJob.value)
                            ? (openBlock(), createElementBlock("section", _hoisted_193, [
                                createBaseVNode("div", _hoisted_194, [
                                    createBaseVNode("strong", _hoisted_195, toDisplayString(activeJob.value), 1),
                                    createBaseVNode("span", {
                                        class: normalizeClass(["badge", progress.value.phase || progress.value.state || 'running'])
                                    }, toDisplayString(progress.value.phase || progress.value.state || "已入队"), 3)
                                ]),
                                createBaseVNode("div", {
                                    class: normalizeClass(["progress-track", progress.value.phase === 'failed' ? 'failed' : 'done']),
                                    style: { "margin-bottom": "8px" }
                                }, [
                                    createBaseVNode("i", {
                                        style: normalizeStyle({ width: progressPct() + '%' })
                                    }, null, 4)
                                ], 2),
                                createBaseVNode("div", _hoisted_196, [
                                    (progress.value.step)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 0 }, [
                                            createTextVNode(toDisplayString(progress.value.step) + " · ", 1)
                                        ], 64))
                                        : createCommentVNode("v-if", true),
                                    (progress.value.total || progress.value.frames)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                            createTextVNode(" 进度 " + toDisplayString(progress.value.done || 0) + " / " + toDisplayString(progress.value.total || progress.value.frames), 1)
                                        ], 64))
                                        : createCommentVNode("v-if", true),
                                    (progress.value.error)
                                        ? (openBlock(), createElementBlock(Fragment, { key: 2 }, [
                                            _cache[132] || (_cache[132] = createTextVNode(" · ", -1)),
                                            createBaseVNode("span", _hoisted_197, toDisplayString(progress.value.error), 1)
                                        ], 64))
                                        : createCommentVNode("v-if", true)
                                ]),
                                createBaseVNode("div", _hoisted_198, [
                                    createVNode(_component_router_link, {
                                        class: "btn sm secondary",
                                        to: `/results/${encodeURIComponent(activeJob.value)}`
                                    }, {
                                        default: withCtx(() => [...(_cache[133] || (_cache[133] = [
                                                createTextVNode(" 打开结果查看器 ", -1)
                                            ]))]),
                                        _: 1
                                    }, 8, ["to"]),
                                    createVNode(_component_router_link, {
                                        class: "btn sm ghost",
                                        to: "/tasks"
                                    }, {
                                        default: withCtx(() => [...(_cache[134] || (_cache[134] = [
                                                createTextVNode("任务中心", -1)
                                            ]))]),
                                        _: 1
                                    })
                                ])
                            ]))
                            : createCommentVNode("v-if", true)
                    ])
                ], 2),
                createCommentVNode(" 从素材库添加配额标牌抽屉 "),
                createVNode(_sfc_main$7, {
                    open: showAddSignDrawer.value,
                    title: `从 ${country.value} 素材库添加标牌`,
                    subtitle: "点击标牌即可加入当前按类配额列表",
                    width: "480px",
                    onClose: _cache[66] || (_cache[66] = ($event) => (showAddSignDrawer.value = false))
                }, {
                    default: withCtx(() => [
                        withDirectives(createBaseVNode("input", {
                            "onUpdate:modelValue": _cache[65] || (_cache[65] = ($event) => ((addSignSearch).value = $event)),
                            placeholder: "搜索标牌类别名（如 speed_limit / warning）…",
                            style: { "width": "100%" }
                        }, null, 512), [
                            [vModelText, addSignSearch.value]
                        ]),
                        createBaseVNode("div", _hoisted_199, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(addableSigns.value, (cls) => {
                                return (openBlock(), createElementBlock("div", {
                                    key: cls,
                                    class: "obj-target-item",
                                    onClick: ($event) => (addSignToQuota(cls))
                                }, [
                                    createBaseVNode("div", _hoisted_201, [
                                        createBaseVNode("div", _hoisted_202, [
                                            createVNode(_sfc_main$2, {
                                                src: `/api/tsr/library/thumb?country=${encodeURIComponent(country.value)}&class=${encodeURIComponent(cls)}`,
                                                label: cls
                                            }, null, 8, ["src", "label"])
                                        ]),
                                        createBaseVNode("span", _hoisted_203, toDisplayString(cls), 1)
                                    ]),
                                    _cache[135] || (_cache[135] = createBaseVNode("span", { class: "link-btn" }, "+ 添加", -1))
                                ], 8, _hoisted_200));
                            }), 128))
                        ])
                    ]),
                    _: 1
                }, 8, ["open", "title"])
            ]));
        };
    }
});

const _hoisted_1 = { class: "page" };
const _hoisted_2 = { class: "page-head" };
const _hoisted_3 = { class: "head-actions" };
const _hoisted_4 = ["disabled"];
const _hoisted_5 = {
    key: 0,
    class: "panel",
    style: { "padding": "12px 16px" }
};
const _hoisted_6 = { style: { "display": "flex", "align-items": "center", "gap": "10px", "flex-wrap": "wrap" } };
const _hoisted_7 = ["onClick"];
const _hoisted_8 = {
    key: 0,
    style: { "max-height": "240px", "overflow": "auto", "margin-top": "10px" }
};
const _hoisted_9 = { class: "mono" };
const _hoisted_10 = { key: 0 };
const _hoisted_11 = {
    key: 1,
    class: "alert-box danger"
};
const _hoisted_12 = {
    key: 2,
    class: "alert-box info",
    style: { "justify-content": "space-between", "flex-wrap": "wrap" }
};
const _hoisted_13 = { style: { "display": "flex", "align-items": "center", "gap": "10px", "flex-wrap": "wrap" } };
const _hoisted_21 = { class: "stat-row" };
const _hoisted_22 = { class: "filters" };
const _hoisted_23 = {
    class: "tabs",
    style: { "flex-wrap": "wrap" }
};
const _hoisted_24 = { class: "filter-right" };
const _hoisted_25 = { style: { "display": "flex", "gap": "5px", "align-items": "center" } };
const _hoisted_26 = ["value"];
const _hoisted_27 = { class: "search-box" };
const _hoisted_28 = { class: "table-wrap" };
const _hoisted_29 = { class: "data-table" };
const _hoisted_30 = ["onClick"];
const _hoisted_31 = ["checked", "disabled", "onChange"];
const _hoisted_32 = { class: "task-title-cell" };
const _hoisted_33 = ["title"];
const _hoisted_34 = { class: "task-id-sub mono" };
const _hoisted_35 = ["title"];
const _hoisted_36 = ["onClick"];
const _hoisted_37 = ["title"];
const _hoisted_38 = { class: "mono" };
const _hoisted_39 = {
    key: 0,
    class: "muted",
    style: { "display": "block" }
};
const _hoisted_40 = ["title"];
const _hoisted_41 = {
    class: "muted",
    style: { "color": "var(--text)" }
};
const _hoisted_42 = { class: "progress-cell" };
const _hoisted_43 = { class: "progress-meta-row mono" };
const _hoisted_44 = ["title"];
const _hoisted_45 = { key: 0 };
const _hoisted_46 = { key: 1 };
const _hoisted_47 = { key: 2 };
const _hoisted_48 = {
    key: 1,
    class: "progress-tags"
};
const _hoisted_49 = {
    key: 0,
    class: "pm-valid"
};
const _hoisted_50 = { class: "pm-scan" };
const _hoisted_51 = {
    class: "num",
    style: { "font-weight": "600" }
};
const _hoisted_52 = {
    key: 0,
    class: "muted"
};
const _hoisted_53 = {
    key: 1,
    class: "muted mono",
    style: { "font-size": "11px" }
};
const _hoisted_54 = { class: "mono muted" };
const _hoisted_55 = {
    key: 0,
    class: "row-actions"
};
const _hoisted_56 = ["onClick"];
const _hoisted_57 = ["onClick"];
const _hoisted_58 = ["disabled", "onClick"];
const _hoisted_59 = {
    key: 1,
    class: "row-actions"
};
const _hoisted_60 = ["disabled", "onClick"];
const _hoisted_61 = ["disabled", "onClick"];
const _hoisted_62 = ["onClick"];
const _hoisted_63 = ["onClick"];
const _hoisted_64 = ["onClick"];
const _hoisted_65 = ["onClick"];
const _hoisted_66 = ["onClick"];
const _hoisted_67 = ["onClick"];
const _hoisted_68 = ["onClick"];
const _hoisted_69 = ["onClick"];
const _hoisted_70 = ["onClick"];
const _hoisted_71 = ["onClick"];
const _hoisted_72 = { key: 0 };
const _hoisted_73 = {
    colspan: "9",
    class: "empty"
};
const _hoisted_74 = { class: "pager" };
const _hoisted_75 = { class: "pager-btns" };
const _hoisted_76 = ["disabled"];
const _hoisted_77 = ["disabled"];
const _hoisted_78 = {
    key: 0,
    class: "panel",
    style: { "padding": "14px" }
};
const _hoisted_79 = { key: 0 };
const _hoisted_80 = {
    class: "muted",
    style: { "max-height": "120px", "overflow": "auto" }
};
const _hoisted_81 = ["disabled"];
const _hoisted_82 = {
    class: "muted",
    style: { "overflow-wrap": "anywhere" }
};
const _hoisted_83 = {
    key: 0,
    style: { "color": "var(--danger)" }
};
const _hoisted_84 = {
    key: 1,
    class: "muted"
};
const _hoisted_85 = { class: "panel" };
const _hoisted_86 = { class: "path-row" };
const _hoisted_87 = ["disabled"];
const _hoisted_88 = { class: "panel" };
const _hoisted_89 = {
    key: 0,
    class: "muted"
};
const _hoisted_90 = {
    key: 1,
    class: "kv-grid"
};
const _hoisted_91 = { class: "kv-item" };
const _hoisted_92 = { class: "kv-item" };
const _hoisted_93 = { class: "kv-item" };
const _hoisted_94 = { class: "kv-item" };
const _hoisted_95 = { class: "kv-item" };
const _hoisted_96 = { class: "badge neutral" };
const _hoisted_97 = { class: "kv-item" };
const _hoisted_98 = { class: "panel" };
const _hoisted_99 = { class: "kv-grid" };
const _hoisted_100 = { class: "kv-item" };
const _hoisted_101 = { class: "mono" };
const _hoisted_102 = { class: "kv-item" };
const _hoisted_103 = { class: "kv-item" };
const _hoisted_104 = { class: "mono" };
const _hoisted_105 = { class: "kv-item" };
const _hoisted_106 = { class: "mono" };
const _hoisted_107 = {
    key: 0,
    class: "kv-item"
};
const _hoisted_108 = { class: "mono" };
const _hoisted_109 = {
    key: 1,
    class: "kv-item"
};
const _hoisted_110 = {
    key: 2,
    class: "kv-item wide"
};
const _hoisted_111 = { class: "mono" };
const _hoisted_112 = { class: "kv-item wide" };
const _hoisted_113 = { style: { "display": "flex", "align-items": "center", "gap": "6px" } };
const _hoisted_114 = {
    class: "mono break",
    style: { "font-size": "11.5px" }
};
const _hoisted_115 = {
    key: 0,
    class: "alert-box danger",
    style: { "margin-top": "12px", "margin-bottom": "0" }
};
const _hoisted_116 = { class: "break" };
const _hoisted_117 = {
    key: 1,
    style: { "margin-top": "12px", "padding-top": "12px", "border-top": "1px solid var(--border-subtle)" }
};
const _hoisted_118 = { style: { "display": "flex", "justify-content": "space-between", "align-items": "center", "margin-bottom": "8px" } };
const _hoisted_119 = { class: "asset-tags" };
const pageSize = 15;
const _sfc_main = defineComponent({
    __name: 'TaskCenterView',
    setup(__props) {
        const router = useRouter();
        const route = useRoute();
        const store = useTasksStore();
        const clipFallbackTasks = computed(() => (store.clipProgress?.length ? store.clipProgress : store.clipJobs.map((j) => ({
            project: j.project, total: j.n, context_done: 0,
            detect_running: j.state === "running" ? j.n : 0,
            detect_queued: j.state === "queued" ? j.n : 0,
            context_running: 0, context_waiting: 0, detect_failed: 0, context_failed: j.state === "failed" ? j.n : 0,
        }))).map((j) => {
            const running = Number(j.detect_running || 0) + Number(j.context_running || 0);
            const waiting = Number(j.detect_queued || 0) + Number(j.context_waiting || 0);
            const failed = Number(j.detect_failed || 0) + Number(j.context_failed || 0);
            const stage = Number(j.context_running || 0) > 0 ? "Context 推理中"
                : Number(j.detect_running || 0) > 0 ? "Detect 推理中"
                    : Number(j.context_waiting || 0) > 0 ? "等待 Context"
                        : Number(j.detect_queued || 0) > 0 ? "等待 Detect"
                            : failed > 0 ? "有失败任务" : "已完成";
            return {
                job: `clip:${j.project}`, displayName: `${j.project} · Clip 标签重判`,
                module: "CLIP", source: `Clip 自动判定 · ${stage}`, country: "",
                state: j.paused ? "paused" : running > 0 ? "running" : waiting > 0 ? "queued" : failed > 0 ? "failed" : "done",
                frames: Number(j.total || 0), n: Number(j.total || 0), done: Number(j.context_done || 0), created: 0,
                params: { project: j.project, progress: j },
            };
        })
            .filter((t) => !store.tasks.some((s) => s.job === t.job)));
        const allTasks = computed(() => [...store.tasks, ...clipFallbackTasks.value]);
        const ui = useUiStore();
        const activeTab = ref("ALL");
        const activeModule = ref("ALL");
        const activeCountry = ref("ALL");
        const dateRange = ref("all");
        const query = ref("");
        const page = ref(1);
        const outputOnly = ref(false), outputClass = ref("");
        const deliveryOpen = ref(false), deliveryPath = ref("/mnt/Data_Platform/delivery"), deliveryMode = ref("preview");
        const deliverySelection = ref([]), deliveryBusy = ref(false);
        function openDelivery(jobs = []) { deliverySelection.value = jobs; deliveryOpen.value = true; openMenuJob.value = ""; }
        function applyRoute() {
            outputOnly.value = route.query.output === "1";
            activeModule.value = String(route.query.module || "ALL");
            activeCountry.value = String(route.query.country || "ALL");
            outputClass.value = String(route.query.class || "");
            if (outputOnly.value)
                activeTab.value = "ALL";
            if (route.query.delivery === "1")
                openDelivery(route.query.job ? [String(route.query.job)] : []);
        }
        watch(() => route.fullPath, applyRoute);
        async function submitDelivery() {
            if (!deliverySelection.value.length || !deliveryPath.value.trim())
                return ui.toast("请选择产出任务和目标目录", "warn");
            deliveryBusy.value = true;
            try {
                const r = await fetch("/api/clip-flow/delivery", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ jobs: deliverySelection.value, path: deliveryPath.value.trim(), mode: deliveryMode.value }) });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "交付失败");
                ui.toast("交付任务已提交", "success");
                deliverySelection.value = [];
                pickedDelete.value = {};
                await store.fetchAll(true);
            }
            catch (e) {
                ui.toast(e.message, "error");
            }
            finally {
                deliveryBusy.value = false;
            }
        }
        const selectedJob = ref("");
        const openMenuJob = ref("");
        const editingName = ref("");
        const savingName = ref(false);
        const pickedDelete = ref({});
        const deletingBatch = ref(false);
        const pickedDeleteIds = computed(() => Object.keys(pickedDelete.value).filter((k) => pickedDelete.value[k]));
        const pickedOutputs = computed(() => allTasks.value.filter(t => pickedDelete.value[t.job] && t.outputJob).map(t => t.outputJob));
        async function deleteSelectedTasks(jobs) {
            const list = jobs || pickedDeleteIds.value;
            if (!list.length || deletingBatch.value)
                return;
            const screens = list.filter(j => /^[0-9a-f]{32}$/.test(j)).length;
            const clips = list.filter(j => j.startsWith("clip:")).length;
            const confirmText = [
                `确认删除选中的 ${list.length} 项？此操作不可恢复。`,
                screens && `${screens} 个清洗任务将删除记录、候选清单和复核结果。保留清洗项目、源数据和已下载文件。`,
                clips && `${clips} 个 CLIP 项目将清除全部 Clip、判定证据、索引和关联记录，保留原始数据。`,
                list.length > screens + clips && "其他任务的产出目录与标注将一并删除。",
            ].filter(Boolean).join("\n");
            if (!window.confirm(confirmText))
                return;
            deletingBatch.value = true;
            openMenuJob.value = "";
            try {
                const r = await fetch("/api/task/delete_batch", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ jobs: list }),
                });
                const d = await r.json();
                if (!r.ok || !d.ok)
                    throw new Error(d.error || "删除失败");
                const removed = new Set((d.okJobs || []).map((item) => item.job));
                for (const id of removed)
                    delete pickedDelete.value[id];
                if (removed.has(selectedJob.value))
                    selectedJob.value = "";
                if (d.failJobs?.length)
                    ui.toast(`已删除 ${removed.size} 项，${d.failJobs.length} 项失败（${d.failJobs[0].error}）`, "error");
                else
                    ui.toast(`已删除 ${removed.size} 个任务`, "success");
                store.fetchAll(true);
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
            finally {
                deletingBatch.value = false;
            }
        }
        let pollTimer = null;
        function isShortfall(t) {
            return typeof t.quota_gap === "number" && t.quota_gap > 0;
        }
        function isPendingReview(t) {
            return t.state === "done" && t.training_eligible === false;
        }
        function isFailed(t) {
            return t.state === "failed" || t.state === "stopped";
        }
        const availableCountries = computed(() => {
            const s = new Set();
            for (const t of allTasks.value) {
                if (t.country)
                    s.add(t.country);
            }
            return Array.from(s).sort();
        });
        const tabCounts = computed(() => {
            const c = {
                ALL: 0,
                running: 0,
                paused: 0,
                queued: 0,
                done: 0,
                shortfall: 0,
                pending_review: 0,
                failed: 0,
                archived: 0,
            };
            for (const t of allTasks.value) {
                if (t.archived) {
                    c.archived++;
                    continue;
                }
                c.ALL++;
                if (t.state === "running")
                    c.running++;
                else if (t.state === "paused")
                    c.paused++;
                else if (t.state === "queued")
                    c.queued++;
                else if (isFailed(t))
                    c.failed++;
                else if (t.state === "done")
                    c.done++;
                if (isShortfall(t))
                    c.shortfall++;
                if (isPendingReview(t))
                    c.pending_review++;
            }
            return c;
        });
        const filtered = computed(() => {
            const q = query.value.trim().toLowerCase();
            const nowSec = Date.now() / 1000;
            const minCreated = dateRange.value === "today"
                ? nowSec - 86400
                : dateRange.value === "7d"
                    ? nowSec - 7 * 86400
                    : 0;
            return allTasks.value.filter((t) => {
                if (activeTab.value === "archived") {
                    if (!t.archived)
                        return false;
                }
                else if (t.archived && !outputOnly.value) {
                    return false;
                }
                if (outputOnly.value && !t.outputJob)
                    return false;
                if (outputClass.value && !t.outputClasses?.includes(outputClass.value))
                    return false;
                if (activeTab.value === "running" && t.state !== "running")
                    return false;
                if (activeTab.value === "paused" && t.state !== "paused")
                    return false;
                if (activeTab.value === "queued" && t.state !== "queued")
                    return false;
                if (activeTab.value === "done" && t.state !== "done")
                    return false;
                if (activeTab.value === "shortfall" && !isShortfall(t))
                    return false;
                if (activeTab.value === "pending_review" && !isPendingReview(t))
                    return false;
                if (activeTab.value === "failed" && !isFailed(t))
                    return false;
                if (activeModule.value !== "ALL" && t.module !== activeModule.value)
                    return false;
                if (activeCountry.value !== "ALL" && t.country !== activeCountry.value)
                    return false;
                if (minCreated > 0 && (t.created || 0) < minCreated)
                    return false;
                if (!q)
                    return true;
                const hay = `${t.screen?.target || ""} ${t.screen?.groupName || ""} ${t.displayName} ${t.job} ${t.module} ${t.country} ${t.source} ${t.dataset || ""}`.toLowerCase();
                return hay.includes(q);
            });
        });
        const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize)));
        const paged = computed(() => {
            const start = (page.value - 1) * pageSize;
            return filtered.value.slice(start, start + pageSize);
        });
        const selectedTaskRow = computed(() => store.tasks.find((t) => t.job === selectedJob.value) || null);
        const selectedDetail = computed(() => store.details[selectedJob.value] || null);
        watch([activeTab, activeModule, activeCountry, dateRange, query, outputOnly, outputClass], () => {
            page.value = 1;
        });
        function rowBadgeClass(t) {
            if (t.state === "running" || t.state === "queued")
                return t.state;
            if (t.state === "paused")
                return "warn";
            if (isFailed(t))
                return "failed";
            if (isShortfall(t))
                return "warn";
            if (isPendingReview(t))
                return "pending_review";
            if (t.state === "done")
                return "done";
            return "neutral";
        }
        function rowBadgeText(t) {
            if (t.screen?.phase)
                return t.screen.phase;
            if (t.state === "running")
                return "运行中";
            if (t.state === "paused")
                return "已暂停";
            if (t.state === "queued")
                return "排队中";
            if (t.state === "stopped")
                return "已停止";
            if (t.state === "failed")
                return "异常失败";
            if (isShortfall(t))
                return "存在缺额";
            if (isPendingReview(t))
                return "待复核";
            if (t.state === "done")
                return "已完成";
            return t.state || "未知";
        }
        function rowProgressPct(t) {
            if (t.state === "done")
                return 100;
            if (isFailed(t))
                return t.frames > 0 && t.done > 0 ? Math.min(100, Number(((t.done / t.frames) * 100).toFixed(2))) : 100;
            if (t.frames > 0)
                return Math.max(2, Math.min(99.99, Number(((t.done / t.frames) * 100).toFixed(2))));
            return t.state === "running" ? 30 : 8;
        }
        function rowProgressLabel(t) {
            if (t.module === "CLIP")
                return `${t.done || 0}/${t.frames || 0} 已完成`;
            if (t.state === "done")
                return "100.00%";
            if (t.frames > 0) {
                const pct = Math.min(100, Math.max(0, (t.done / t.frames) * 100));
                return `${pct.toFixed(2)}%`;
            }
            return t.state === "running" ? "运行中" : "0.00%";
        }
        function formatCompactNum(n) {
            const v = Number(n || 0);
            if (v >= 10000)
                return `${(v / 10000).toFixed(1)}w`;
            return String(v);
        }
        function formatOutput(t) {
            if (t.outputFrames != null)
                return t.outputFrames.toLocaleString() + " 帧";
            if (t.module === "TSR") {
                if (t.n > 0 && t.frames > 0 && t.n !== t.frames) {
                    return `${t.n} 标牌`;
                }
                return `${t.n || t.frames || 0} 张`;
            }
            return `${t.n || t.done || t.frames || 0} 帧`;
        }
        function formatTime(ts) {
            if (!ts)
                return "—";
            const d = new Date(ts * 1000);
            if (Number.isNaN(d.getTime()))
                return "—";
            const mm = String(d.getMonth() + 1).padStart(2, "0");
            const dd = String(d.getDate()).padStart(2, "0");
            const hh = String(d.getHours()).padStart(2, "0");
            const mi = String(d.getMinutes()).padStart(2, "0");
            return `${mm}-${dd} ${hh}:${mi}`;
        }
        function stateCn(s) {
            return {
                done: "已完成",
                running: "运行中",
                queued: "排队中",
                failed: "失败",
                stopped: "已停止",
                unknown: "未知",
                satisfied: "已满足",
                unmet: "存在缺额",
                none: "无配额约束",
                passed: "质检通过",
                failed_quality: "质检未通过",
                failed_qc: "质检未通过",
                pending_review: "待人工复核",
                unchecked: "未检查",
                complete: "XML 完整匹配",
                partial: "部分匹配",
                prelabel_only: "仅预标注",
                not_exported: "未导出",
            }[s || ""] || s || "未知";
        }
        function pct(v) {
            return v == null ? "—" : `${(v * 100).toFixed(1)}%`;
        }
        async function stopScreen(t) {
            if (!window.confirm("停止此清洗任务？停止后无法续跑。"))
                return;
            try {
                const res = await fetch("/api/frame-screen", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: t.job, action: "stop" }) });
                const result = await res.json();
                if (!result.ok)
                    throw Error(result.error);
                ui.toast("已请求停止", "success");
                await store.fetchAll(true);
            }
            catch (e) {
                ui.toast(e.message, "error");
            }
        }
        function openTaskDetail(t) {
            if (t.screen) {
                router.push({ path: "/cleaning", query: { tab: "objects", mode: t.screen.mode, group: t.screen.group, screenJob: t.job } });
                return;
            }
            if (t.module === "CLIP") {
                const p = t.params || {};
                router.push({ path: "/warehouse", query: { tab: "clips", project: p.project } });
                return;
            }
            selectedJob.value = t.job;
            editingName.value = t.customName || t.displayName;
            openMenuJob.value = "";
            store.fetchDetail(t.job);
        }
        function openResult(t) {
            if (t.module === "CLIP") {
                router.push({ path: "/warehouse", query: { tab: "clips", project: t.params?.project } });
                return;
            }
            router.push(`/results/${encodeURIComponent(t.job)}`);
        }
        async function saveCustomName() {
            if (!selectedJob.value)
                return;
            savingName.value = true;
            try {
                await store.updateTaskMeta(selectedJob.value, { name: editingName.value.trim() });
                ui.toast("任务名称已更新", "success");
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
            finally {
                savingName.value = false;
            }
        }
        const pausingJob = ref("");
        async function onTogglePause(t) {
            if (pausingJob.value)
                return;
            const wantPause = t.state !== "paused";
            pausingJob.value = t.job;
            openMenuJob.value = "";
            try {
                await store.togglePauseTask(t.job, wantPause);
                ui.toast(wantPause ? `任务已暂停：${t.displayName}` : `任务已继续运行：${t.displayName}`, "info");
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
            finally {
                pausingJob.value = "";
            }
        }
        async function onStopCleanEarly(t) {
            if (!window.confirm(`确认提前结束「${t.displayName}」并保留当前已产出的 ${t.done || t.n} 帧归档入库？`))
                return;
            openMenuJob.value = "";
            try {
                const d = await store.stopCleanTaskEarly(t.job);
                ui.toast(`已截停归档 ${d.frame_count} 帧有效数据`, "success");
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
        }
        async function toggleArchive(t) {
            openMenuJob.value = "";
            try {
                await store.updateTaskMeta(t.job, { archived: !t.archived });
                ui.toast(t.archived ? "已移出归档" : "任务已归档", "info");
            }
            catch (e) {
                ui.toast(String(e.message || e), "error");
            }
        }
        async function stopBatchTask(t) {
            if (t.module !== "TSR" || t.state !== "running")
                return;
            if (!window.confirm(`停止任务 ${t.job}？这会终止当前运行的 TSR 批量渲染进程。`))
                return;
            try {
                await fetch("/api/kill", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ pattern: "batch_walk" }),
                });
                ui.toast("已发送停止批量渲染指令", "info");
                openMenuJob.value = "";
                await store.fetchAll(true);
            }
            catch (e) {
                ui.toast("停止失败：" + String(e.message || e), "error");
            }
        }
        const menuPos = ref({ top: 0, left: 0 });
        function toggleMenu(ev, job) {
            if (openMenuJob.value === job) {
                openMenuJob.value = "";
                return;
            }
            const r = ev.currentTarget.getBoundingClientRect();
            const menuW = 190;
            const menuH = 330;
            const top = r.bottom + 4 + menuH > window.innerHeight ? Math.max(8, r.top - menuH - 4) : r.bottom + 4;
            menuPos.value = { top, left: Math.max(8, r.right - menuW) };
            openMenuJob.value = job;
        }
        function closeDropdowns() {
            openMenuJob.value = "";
        }
        const productionBatches = ref([]);
        const activeBatchDetail = ref(null);
        async function fetchProductionBatches() {
            try {
                const d = await fetch("/api/taskclip/batch-list").then(r => r.json());
                if (d.ok)
                    productionBatches.value = (d.batches || []).filter((b) => b.sensor_pool_id);
                if (activeBatchDetail.value)
                    activeBatchDetail.value = productionBatches.value.find(b => b.job === activeBatchDetail.value?.job) || null;
            }
            catch { }
        }
        function refreshVisibleTasks() {
            if (document.hidden)
                return;
            void store.fetchAll(true);
            void fetchProductionBatches();
            if (selectedJob.value)
                void store.fetchDetail(selectedJob.value, true);
        }
        onMounted(() => {
            applyRoute();
            store.fetchAll();
            fetchProductionBatches();
            window.addEventListener("click", closeDropdowns);
            window.addEventListener("scroll", closeDropdowns, true);
            document.addEventListener("visibilitychange", refreshVisibleTasks);
            pollTimer = window.setInterval(refreshVisibleTasks, 12000);
        });
        onUnmounted(() => {
            window.removeEventListener("click", closeDropdowns);
            window.removeEventListener("scroll", closeDropdowns, true);
            document.removeEventListener("visibilitychange", refreshVisibleTasks);
            if (pollTimer)
                window.clearInterval(pollTimer);
        });
        return (_ctx, _cache) => {
            const _component_router_link = resolveComponent("router-link");
            return (openBlock(), createElementBlock("div", _hoisted_1, [
                createBaseVNode("div", _hoisted_2, [
                    _cache[36] || (_cache[36] = createBaseVNode("h1", null, "任务中心", -1)),
                    (openBlock(true), createElementBlock(Fragment, null, renderList(unref(store).intakeJobs.filter(j => j.state !== 'done'), (j) => {
                        return (openBlock(), createBlock(_component_router_link, {
                            key: j.id,
                            class: "btn secondary",
                            title: j.error,
                            to: { path: '/warehouse', query: { tab: 'clips', intake: '1' } }
                        }, {
                            default: withCtx(() => [
                                createTextVNode(toDisplayString(j.project) + " · 入库" + toDisplayString(j.state === 'running' ? '处理中' : j.state === 'failed' ? '失败' : '排队中'), 1)
                            ]),
                            _: 2
                        }, 1032, ["title"]));
                    }), 128)),
                    createBaseVNode("div", _hoisted_3, [
                        (pickedOutputs.value.length)
                            ? (openBlock(), createElementBlock("button", {
                                key: 0,
                                class: "btn secondary",
                                onClick: _cache[0] || (_cache[0] = ($event) => (openDelivery(pickedOutputs.value)))
                            }, "交付选中 (" + toDisplayString(pickedOutputs.value.length) + ")", 1))
                            : createCommentVNode("v-if", true),
                        (pickedDeleteIds.value.length)
                            ? (openBlock(), createElementBlock("button", {
                                key: 1,
                                type: "button",
                                class: "btn danger",
                                disabled: deletingBatch.value,
                                onClick: _cache[1] || (_cache[1] = ($event) => (deleteSelectedTasks()))
                            }, [
                                createVNode(_sfc_main$8, {
                                    name: "trash",
                                    size: 14
                                }),
                                createBaseVNode("span", null, "删除选中 (" + toDisplayString(pickedDeleteIds.value.length) + ")", 1)
                            ], 8, _hoisted_4))
                            : createCommentVNode("v-if", true),
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn secondary",
                            onClick: _cache[2] || (_cache[2] = ($event) => (openDelivery()))
                        }, " 交付记录 · " + toDisplayString(unref(store).deliveryJobs.length), 1),
                        createVNode(_component_router_link, {
                            class: "btn",
                            to: activeModule.value === 'CLEAN' ? '/cleaning?tab=objects&mode=object' : '/workbench'
                        }, {
                            default: withCtx(() => [
                                createVNode(_sfc_main$8, {
                                    name: "plus",
                                    size: 15
                                }),
                                _cache[35] || (_cache[35] = createBaseVNode("span", null, "新建任务", -1))
                            ]),
                            _: 1
                        }, 8, ["to"])
                    ])
                ]),
                (productionBatches.value.length)
                    ? (openBlock(), createElementBlock("div", _hoisted_5, [
                        createBaseVNode("div", _hoisted_6, [
                            _cache[37] || (_cache[37] = createBaseVNode("b", null, "批量生产", -1)),
                            (openBlock(true), createElementBlock(Fragment, null, renderList(productionBatches.value.slice(0, 5), (b) => {
                                return (openBlock(), createElementBlock("button", {
                                    key: b.job,
                                    class: "btn sm secondary",
                                    onClick: ($event) => (activeBatchDetail.value = activeBatchDetail.value?.job === b.job ? null : b)
                                }, toDisplayString(b.module.toUpperCase()) + " · " + toDisplayString(b.clips.filter((c) => c.state === 'done').length) + "/" + toDisplayString(b.clips.length) + " 段 · " + toDisplayString(b.phase === 'done' ? '已结束' : b.phase === 'failed' ? '中断' : '处理中'), 9, _hoisted_7));
                            }), 128))
                        ]),
                        (activeBatchDetail.value)
                            ? (openBlock(), createElementBlock("div", _hoisted_8, [
                                (openBlock(true), createElementBlock(Fragment, null, renderList(activeBatchDetail.value.clips, (c, i) => {
                                    return (openBlock(), createElementBlock("div", {
                                        key: i,
                                        style: { "display": "flex", "gap": "12px", "padding": "6px", "border-bottom": "1px solid var(--border-subtle)" }
                                    }, [
                                        createBaseVNode("span", null, toDisplayString(i + 1) + " · " + toDisplayString(c.state), 1),
                                        createBaseVNode("span", _hoisted_9, toDisplayString(c.job || c.path), 1),
                                        (c.error)
                                            ? (openBlock(), createElementBlock("span", _hoisted_10, toDisplayString(c.error), 1))
                                            : createCommentVNode("v-if", true)
                                    ]));
                                }), 128))
                            ]))
                            : createCommentVNode("v-if", true)
                    ]))
                    : createCommentVNode("v-if", true),
                (unref(store).error)
                    ? (openBlock(), createElementBlock("div", _hoisted_11, [
                        createVNode(_sfc_main$8, {
                            name: "alert",
                            size: 15
                        }),
                        createBaseVNode("span", null, "任务同步异常：" + toDisplayString(unref(store).error), 1)
                    ]))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" 实时 GPU 任务队列提示条 (§6.5) "),
                (unref(store).activeCount > 0)
                    ? (openBlock(), createElementBlock("div", _hoisted_12, [
                        createBaseVNode("div", _hoisted_13, [
                            createVNode(_sfc_main$8, {
                                name: "gpu",
                                size: 16
                            }),
                            createBaseVNode("strong", null, "GPU 渲染队列运行中 (" + toDisplayString(unref(store).activeCount) + ")：", 1),
                            (openBlock(true), createElementBlock(Fragment, null, renderList(unref(store).activeQueue.slice(0, 2), (qt, idx) => {
                                return (openBlock(), createElementBlock("span", {
                                    key: qt.job,
                                    class: "mono"
                                }, " [" + toDisplayString(idx + 1) + "] " + toDisplayString(qt.module) + " · " + toDisplayString(qt.displayName) + " (" + toDisplayString(qt.done) + "/" + toDisplayString(qt.frames || "—") + ") ", 1));
                            }), 128))
                        ]),
                        createBaseVNode("button", {
                            type: "button",
                            class: "link-btn",
                            onClick: _cache[3] || (_cache[3] = ($event) => (unref(ui).queueDrawerOpen = true))
                        }, "查看完整队列 →")
                    ]))
                    : createCommentVNode("v-if", true),
                createCommentVNode(" Clip 自动判定任务：与生产任务统一的列表样式 "),
                createCommentVNode("v-if", true),
                createCommentVNode(" 生产概览指标卡（点击快捷筛选） "),
                createBaseVNode("div", _hoisted_21, [
                    createBaseVNode("div", {
                        class: normalizeClass(["stat-card clickable", { 'active-card': activeTab.value === 'ALL' }]),
                        onClick: _cache[4] || (_cache[4] = ($event) => (activeTab.value = 'ALL'))
                    }, [
                        _cache[44] || (_cache[44] = createBaseVNode("span", null, "生产任务总数", -1)),
                        createBaseVNode("b", null, toDisplayString(tabCounts.value.ALL), 1)
                    ], 2),
                    createBaseVNode("div", {
                        class: normalizeClass(["stat-card blue clickable", { 'active-card': activeTab.value === 'running' }]),
                        onClick: _cache[5] || (_cache[5] = ($event) => (activeTab.value = 'running'))
                    }, [
                        _cache[45] || (_cache[45] = createBaseVNode("span", null, "运行 / 排队中", -1)),
                        createBaseVNode("b", null, toDisplayString(tabCounts.value.running + tabCounts.value.queued), 1)
                    ], 2),
                    createBaseVNode("div", {
                        class: normalizeClass(["stat-card green clickable", { 'active-card': activeTab.value === 'done' }]),
                        onClick: _cache[6] || (_cache[6] = ($event) => (activeTab.value = 'done'))
                    }, [
                        _cache[46] || (_cache[46] = createBaseVNode("span", null, "已完成生产", -1)),
                        createBaseVNode("b", null, toDisplayString(tabCounts.value.done), 1)
                    ], 2),
                    createBaseVNode("div", {
                        class: normalizeClass(["stat-card warn clickable", { 'active-card': activeTab.value === 'pending_review' }]),
                        onClick: _cache[7] || (_cache[7] = ($event) => (activeTab.value = 'pending_review'))
                    }, [
                        _cache[47] || (_cache[47] = createBaseVNode("span", null, "待复核 / 存在缺额", -1)),
                        createBaseVNode("b", null, toDisplayString(tabCounts.value.pending_review + tabCounts.value.shortfall), 1)
                    ], 2)
                ]),
                createCommentVNode(" 状态与多维筛选栏 (§6.1) "),
                createBaseVNode("div", _hoisted_22, [
                    createBaseVNode("div", _hoisted_23, [
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: activeTab.value === 'ALL' }),
                            onClick: _cache[8] || (_cache[8] = ($event) => (activeTab.value = 'ALL'))
                        }, [
                            _cache[48] || (_cache[48] = createTextVNode(" 全部 ", -1)),
                            createBaseVNode("small", null, toDisplayString(tabCounts.value.ALL), 1)
                        ], 2),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: activeTab.value === 'running' }),
                            onClick: _cache[9] || (_cache[9] = ($event) => (activeTab.value = 'running'))
                        }, [
                            _cache[49] || (_cache[49] = createTextVNode(" 运行中 ", -1)),
                            createBaseVNode("small", null, toDisplayString(tabCounts.value.running), 1)
                        ], 2),
                        (tabCounts.value.paused > 0 || activeTab.value === 'paused')
                            ? (openBlock(), createElementBlock("button", {
                                key: 0,
                                type: "button",
                                class: normalizeClass({ active: activeTab.value === 'paused' }),
                                onClick: _cache[10] || (_cache[10] = ($event) => (activeTab.value = 'paused'))
                            }, [
                                _cache[50] || (_cache[50] = createTextVNode(" 已暂停 ", -1)),
                                createBaseVNode("small", null, toDisplayString(tabCounts.value.paused), 1)
                            ], 2))
                            : createCommentVNode("v-if", true),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: activeTab.value === 'queued' }),
                            onClick: _cache[11] || (_cache[11] = ($event) => (activeTab.value = 'queued'))
                        }, [
                            _cache[51] || (_cache[51] = createTextVNode(" 排队中 ", -1)),
                            createBaseVNode("small", null, toDisplayString(tabCounts.value.queued), 1)
                        ], 2),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: activeTab.value === 'done' }),
                            onClick: _cache[12] || (_cache[12] = ($event) => (activeTab.value = 'done'))
                        }, [
                            _cache[52] || (_cache[52] = createTextVNode(" 已完成 ", -1)),
                            createBaseVNode("small", null, toDisplayString(tabCounts.value.done), 1)
                        ], 2),
                        (tabCounts.value.shortfall > 0)
                            ? (openBlock(), createElementBlock("button", {
                                key: 1,
                                type: "button",
                                class: normalizeClass({ active: activeTab.value === 'shortfall' }),
                                onClick: _cache[13] || (_cache[13] = ($event) => (activeTab.value = 'shortfall'))
                            }, [
                                _cache[53] || (_cache[53] = createTextVNode(" 存在缺额 ", -1)),
                                createBaseVNode("small", null, toDisplayString(tabCounts.value.shortfall), 1)
                            ], 2))
                            : createCommentVNode("v-if", true),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: activeTab.value === 'pending_review' }),
                            onClick: _cache[14] || (_cache[14] = ($event) => (activeTab.value = 'pending_review'))
                        }, [
                            _cache[54] || (_cache[54] = createTextVNode(" 待复核 ", -1)),
                            createBaseVNode("small", null, toDisplayString(tabCounts.value.pending_review), 1)
                        ], 2),
                        createBaseVNode("button", {
                            type: "button",
                            class: normalizeClass({ active: activeTab.value === 'failed' }),
                            onClick: _cache[15] || (_cache[15] = ($event) => (activeTab.value = 'failed'))
                        }, [
                            _cache[55] || (_cache[55] = createTextVNode(" 异常 ", -1)),
                            createBaseVNode("small", null, toDisplayString(tabCounts.value.failed), 1)
                        ], 2),
                        (tabCounts.value.archived > 0 || activeTab.value === 'archived')
                            ? (openBlock(), createElementBlock("button", {
                                key: 2,
                                type: "button",
                                class: normalizeClass({ active: activeTab.value === 'archived' }),
                                onClick: _cache[16] || (_cache[16] = ($event) => (activeTab.value = 'archived'))
                            }, [
                                _cache[56] || (_cache[56] = createTextVNode(" 已归档 ", -1)),
                                createBaseVNode("small", null, toDisplayString(tabCounts.value.archived), 1)
                            ], 2))
                            : createCommentVNode("v-if", true)
                    ]),
                    createBaseVNode("div", _hoisted_24, [
                        createBaseVNode("label", _hoisted_25, [
                            withDirectives(createBaseVNode("input", {
                                type: "checkbox",
                                "onUpdate:modelValue": _cache[17] || (_cache[17] = ($event) => ((outputOnly).value = $event))
                            }, null, 512), [
                                [vModelCheckbox, outputOnly.value]
                            ]),
                            _cache[57] || (_cache[57] = createTextVNode("仅仿真产出", -1))
                        ]),
                        (outputClass.value)
                            ? (openBlock(), createElementBlock("button", {
                                key: 0,
                                class: "btn sm secondary",
                                onClick: _cache[18] || (_cache[18] = ($event) => (outputClass.value = ''))
                            }, toDisplayString(outputClass.value) + " ×", 1))
                            : createCommentVNode("v-if", true),
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[19] || (_cache[19] = ($event) => ((activeModule).value = $event)),
                            title: "按感知模块筛选"
                        }, [...(_cache[58] || (_cache[58] = [
                                createStaticVNode("<option value=\"ALL\">模块：全部</option><option value=\"CLIP\">CLIP</option><option value=\"CLEAN\">CLEAN</option><option value=\"TSR\">TSR</option><option value=\"OBJ\">OBJ</option><option value=\"GND\">GND</option>", 6)
                            ]))], 512), [
                            [vModelSelect, activeModule.value]
                        ]),
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[20] || (_cache[20] = ($event) => ((activeCountry).value = $event)),
                            title: "按国家地区筛选"
                        }, [
                            _cache[59] || (_cache[59] = createBaseVNode("option", { value: "ALL" }, "国家：全部", -1)),
                            (openBlock(true), createElementBlock(Fragment, null, renderList(availableCountries.value, (cc) => {
                                return (openBlock(), createElementBlock("option", {
                                    key: cc,
                                    value: cc
                                }, toDisplayString(unref(countryLabel)(cc)), 9, _hoisted_26));
                            }), 128))
                        ], 512), [
                            [vModelSelect, activeCountry.value]
                        ]),
                        withDirectives(createBaseVNode("select", {
                            "onUpdate:modelValue": _cache[21] || (_cache[21] = ($event) => ((dateRange).value = $event)),
                            title: "按创建时间筛选"
                        }, [...(_cache[60] || (_cache[60] = [
                                createBaseVNode("option", { value: "all" }, "时间：全部", -1),
                                createBaseVNode("option", { value: "7d" }, "最近 7 天", -1),
                                createBaseVNode("option", { value: "today" }, "最近 24 小时", -1)
                            ]))], 512), [
                            [vModelSelect, dateRange.value]
                        ]),
                        createBaseVNode("div", _hoisted_27, [
                            createVNode(_sfc_main$8, {
                                name: "search",
                                size: 14
                            }),
                            withDirectives(createBaseVNode("input", {
                                "onUpdate:modelValue": _cache[22] || (_cache[22] = ($event) => ((query).value = $event)),
                                placeholder: "搜索任务名称 / ID / 路径…"
                            }, null, 512), [
                                [vModelText, query.value]
                            ])
                        ])
                    ])
                ]),
                createCommentVNode(" 固定列宽无溢出数据表 (§6.2 ~ §6.4) "),
                createBaseVNode("div", _hoisted_28, [
                    createBaseVNode("table", _hoisted_29, [
                        _cache[72] || (_cache[72] = createBaseVNode("colgroup", null, [
                            createBaseVNode("col", { style: { "width": "36px" } }),
                            createBaseVNode("col", { style: { "width": "16%" } }),
                            createBaseVNode("col", { style: { "width": "7.3%" } }),
                            createBaseVNode("col", { style: { "width": "12.4%" } }),
                            createBaseVNode("col", { style: { "width": "7.6%" } }),
                            createBaseVNode("col", { style: { "width": "9.1%" } }),
                            createBaseVNode("col", { style: { "width": "18.7%" } }),
                            createBaseVNode("col", { style: { "width": "8.2%" } }),
                            createBaseVNode("col", { style: { "width": "9.4%" } }),
                            createBaseVNode("col", { style: { "width": "172px" } })
                        ], -1)),
                        _cache[73] || (_cache[73] = createBaseVNode("thead", null, [
                            createBaseVNode("tr", null, [
                                createBaseVNode("th"),
                                createBaseVNode("th", null, "任务名称 / ID"),
                                createBaseVNode("th", null, "模块"),
                                createBaseVNode("th", null, "策略与特征"),
                                createBaseVNode("th", null, "国家"),
                                createBaseVNode("th", null, "状态"),
                                createBaseVNode("th", null, "进度"),
                                createBaseVNode("th", null, "产出"),
                                createBaseVNode("th", null, "时间"),
                                createBaseVNode("th", { class: "col-sticky-right" }, "操作")
                            ])
                        ], -1)),
                        createBaseVNode("tbody", null, [
                            (openBlock(true), createElementBlock(Fragment, null, renderList(paged.value, (t) => {
                                return (openBlock(), createElementBlock("tr", {
                                    key: t.job,
                                    class: normalizeClass({ selected: selectedJob.value === t.job }),
                                    style: { "cursor": "pointer" },
                                    onClick: ($event) => (openTaskDetail(t))
                                }, [
                                    createBaseVNode("td", {
                                        onClick: _cache[23] || (_cache[23] = withModifiers(() => { }, ["stop"]))
                                    }, [
                                        createBaseVNode("input", {
                                            type: "checkbox",
                                            checked: Boolean(pickedDelete.value[t.job]),
                                            disabled: deletingBatch.value || t.state === 'running' || t.state === 'paused' || t.state === 'queued',
                                            onChange: ($event) => (pickedDelete.value[t.job] = !pickedDelete.value[t.job])
                                        }, null, 40, _hoisted_31)
                                    ]),
                                    createBaseVNode("td", null, [
                                        createBaseVNode("div", _hoisted_32, [
                                            createBaseVNode("strong", {
                                                title: t.displayName
                                            }, toDisplayString(t.displayName), 9, _hoisted_33),
                                            createBaseVNode("div", _hoisted_34, [
                                                createBaseVNode("span", {
                                                    title: t.job
                                                }, toDisplayString(t.job), 9, _hoisted_35),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "icon-btn",
                                                    style: { "width": "20px", "height": "20px" },
                                                    title: "复制原始任务 ID",
                                                    onClick: withModifiers(($event) => (unref(ui).copyText(t.job, '任务 ID')), ["stop"])
                                                }, [
                                                    createVNode(_sfc_main$8, {
                                                        name: "copy",
                                                        size: 11
                                                    })
                                                ], 8, _hoisted_36)
                                            ])
                                        ])
                                    ]),
                                    createBaseVNode("td", null, [
                                        createBaseVNode("span", {
                                            class: normalizeClass(["badge", t.module.toLowerCase()])
                                        }, toDisplayString(t.module), 3)
                                    ]),
                                    (t.screen)
                                        ? (openBlock(), createElementBlock("td", {
                                            key: 0,
                                            title: t.source + (t.screen.per_second ? ' · 每秒 1 帧，无时间信息按 10 抽 1' : ' · 每 ' + t.screen.stride + ' 帧取 1 帧')
                                        }, [
                                            createBaseVNode("span", null, [
                                                createTextVNode(toDisplayString(t.screen.target) + " · ", 1),
                                                createBaseVNode("span", _hoisted_38, toDisplayString(t.screen.per_second ? "1 帧/秒" : "1/" + t.screen.stride), 1)
                                            ]),
                                            (t.screen.groupName !== t.screen.target)
                                                ? (openBlock(), createElementBlock("small", _hoisted_39, toDisplayString(t.screen.groupName), 1))
                                                : createCommentVNode("v-if", true)
                                        ], 8, _hoisted_37))
                                        : (openBlock(), createElementBlock("td", {
                                            key: 1,
                                            title: unref(moduleFeatureSummary)(t)
                                        }, [
                                            createBaseVNode("span", _hoisted_41, toDisplayString(unref(moduleFeatureSummary)(t)), 1)
                                        ], 8, _hoisted_40)),
                                    createBaseVNode("td", null, toDisplayString(unref(countryLabel)(t.country)), 1),
                                    createBaseVNode("td", null, [
                                        createBaseVNode("span", {
                                            class: normalizeClass(["badge", rowBadgeClass(t)])
                                        }, [
                                            createBaseVNode("i", {
                                                class: normalizeClass(["status-lamp", rowBadgeClass(t)])
                                            }, null, 2),
                                            createTextVNode(" " + toDisplayString(rowBadgeText(t)), 1)
                                        ], 2)
                                    ]),
                                    createBaseVNode("td", null, [
                                        createBaseVNode("div", _hoisted_42, [
                                            createBaseVNode("div", _hoisted_43, [
                                                (t.screen)
                                                    ? (openBlock(), createElementBlock("div", {
                                                        key: 0,
                                                        class: "progress-tags",
                                                        title: t.screen.policy
                                                    }, [
                                                        createTextVNode(" 已扫 " + toDisplayString(t.done.toLocaleString()) + toDisplayString(t.frames ? ' / ' + t.frames.toLocaleString() : '') + " ", 1),
                                                        (t.screen.reason)
                                                            ? (openBlock(), createElementBlock("small", _hoisted_45, toDisplayString({ goal: "目标达成", exhausted: "遍历完成", stopped: "手动停止", limit: "达到上限" }[t.screen.reason]), 1))
                                                            : (t.screen.goals && Object.keys(t.screen.goals).length)
                                                                ? (openBlock(), createElementBlock("small", _hoisted_46, toDisplayString(Object.entries(t.screen.goals).map(([k, n]) => k + ' ' + (t.screen?.counts?.[k] || 0) + '/' + n).join(' · ')), 1))
                                                                : createCommentVNode("v-if", true),
                                                        (t.screen.unreadable)
                                                            ? (openBlock(), createElementBlock("small", _hoisted_47, "不可读 " + toDisplayString(t.screen.unreadable), 1))
                                                            : createCommentVNode("v-if", true)
                                                    ], 8, _hoisted_44))
                                                    : (openBlock(), createElementBlock("div", _hoisted_48, [
                                                        (t.frames > 0)
                                                            ? (openBlock(), createElementBlock("span", _hoisted_49, [
                                                                _cache[61] || (_cache[61] = createTextVNode(" 有效 ", -1)),
                                                                createBaseVNode("b", null, toDisplayString(t.state === "done" ? (t.n || t.frames) : t.done) + "/" + toDisplayString(t.frames), 1)
                                                            ]))
                                                            : createCommentVNode("v-if", true),
                                                        (t.scanned && t.scanned > 0)
                                                            ? (openBlock(), createElementBlock(Fragment, { key: 1 }, [
                                                                _cache[63] || (_cache[63] = createBaseVNode("span", { class: "pm-sep" }, "·", -1)),
                                                                createBaseVNode("span", _hoisted_50, [
                                                                    _cache[62] || (_cache[62] = createTextVNode("已扫 ", -1)),
                                                                    createBaseVNode("b", null, toDisplayString(formatCompactNum(t.scanned)), 1)
                                                                ])
                                                            ], 64))
                                                            : createCommentVNode("v-if", true)
                                                    ])),
                                                createBaseVNode("span", {
                                                    class: normalizeClass(["pm-pct", t.state === 'running' ? 'running' : isFailed(t) ? 'failed' : isShortfall(t) ? 'warn' : 'done'])
                                                }, toDisplayString(rowProgressLabel(t)), 3)
                                            ]),
                                            createBaseVNode("div", {
                                                class: normalizeClass(["progress-track", t.state === 'running' ? 'running' : isFailed(t) ? 'failed' : isShortfall(t) ? 'warn' : t.state === 'done' ? 'done' : ''])
                                            }, [
                                                createBaseVNode("span", {
                                                    class: "progress-fill",
                                                    style: normalizeStyle({ width: rowProgressPct(t) + '%' })
                                                }, null, 4)
                                            ], 2)
                                        ])
                                    ]),
                                    createBaseVNode("td", null, [
                                        createBaseVNode("div", _hoisted_51, toDisplayString(t.screen ? t.n.toLocaleString() + ' 张候选' : formatOutput(t)), 1),
                                        (t.outputJob)
                                            ? (openBlock(), createElementBlock("small", _hoisted_52, toDisplayString(t.module === 'GND' ? (t.outputSyntheticFrames || 0).toLocaleString() + ' 标线帧' : (t.outputTargets || 0).toLocaleString() + ' 合成实例'), 1))
                                            : createCommentVNode("v-if", true),
                                        (t.auto_qc_rate != null)
                                            ? (openBlock(), createElementBlock("div", _hoisted_53, " QC " + toDisplayString(pct(t.auto_qc_rate)), 1))
                                            : createCommentVNode("v-if", true)
                                    ]),
                                    createBaseVNode("td", _hoisted_54, toDisplayString(formatTime(t.created)), 1),
                                    createBaseVNode("td", {
                                        class: "col-sticky-right allow-overflow",
                                        onClick: _cache[25] || (_cache[25] = withModifiers(() => { }, ["stop"]))
                                    }, [
                                        (t.screen)
                                            ? (openBlock(), createElementBlock("div", _hoisted_55, [
                                                createBaseVNode("button", {
                                                    class: "btn sm secondary",
                                                    onClick: ($event) => (openTaskDetail(t))
                                                }, toDisplayString(t.screen.phase === '待复核' ? '复核' : '查看'), 9, _hoisted_56),
                                                (!t.screen.phase && ['running', 'queued'].includes(t.state))
                                                    ? (openBlock(), createElementBlock("button", {
                                                        key: 0,
                                                        class: "btn sm secondary",
                                                        onClick: ($event) => (stopScreen(t))
                                                    }, toDisplayString(t.state === 'queued' ? '取消排队' : '停止'), 9, _hoisted_57))
                                                    : createCommentVNode("v-if", true),
                                                (['done', 'failed', 'stopped'].includes(t.state))
                                                    ? (openBlock(), createElementBlock("button", {
                                                        key: 1,
                                                        class: "btn sm secondary",
                                                        style: { "color": "var(--danger)" },
                                                        disabled: deletingBatch.value,
                                                        onClick: ($event) => (deleteSelectedTasks([t.job]))
                                                    }, "删除", 8, _hoisted_58))
                                                    : createCommentVNode("v-if", true)
                                            ]))
                                            : (openBlock(), createElementBlock("div", _hoisted_59, [
                                                (t.state === 'running' || t.state === 'queued')
                                                    ? (openBlock(), createElementBlock("button", {
                                                        key: 0,
                                                        type: "button",
                                                        class: "btn sm secondary",
                                                        style: { "color": "#F5B84B", "border-color": "rgba(245, 184, 75, 0.45)" },
                                                        disabled: pausingJob.value === t.job,
                                                        title: "暂停当前任务（保留全部进度，可随时继续）",
                                                        onClick: withModifiers(($event) => (onTogglePause(t)), ["stop"])
                                                    }, " 暂停 ", 8, _hoisted_60))
                                                    : (t.state === 'paused')
                                                        ? (openBlock(), createElementBlock("button", {
                                                            key: 1,
                                                            type: "button",
                                                            class: "btn sm",
                                                            disabled: pausingJob.value === t.job,
                                                            title: "从暂停断点继续执行",
                                                            onClick: withModifiers(($event) => (onTogglePause(t)), ["stop"])
                                                        }, " 继续 ", 8, _hoisted_61))
                                                        : createCommentVNode("v-if", true),
                                                (t.module === 'CLEAN')
                                                    ? (openBlock(), createBlock(_component_router_link, {
                                                        key: 2,
                                                        class: "btn sm secondary",
                                                        to: { path: '/cleaning', query: { pool_id: t.job } }
                                                    }, {
                                                        default: withCtx(() => [...(_cache[64] || (_cache[64] = [
                                                                createTextVNode(" 查看 ", -1)
                                                            ]))]),
                                                        _: 1
                                                    }, 8, ["to"]))
                                                    : (isShortfall(t))
                                                        ? (openBlock(), createBlock(_component_router_link, {
                                                            key: 3,
                                                            class: "btn sm secondary",
                                                            to: `/workbench?parent=${encodeURIComponent(t.job)}`
                                                        }, {
                                                            default: withCtx(() => [...(_cache[65] || (_cache[65] = [
                                                                    createTextVNode(" 补齐 ", -1)
                                                                ]))]),
                                                            _: 1
                                                        }, 8, ["to"]))
                                                        : (openBlock(), createElementBlock("button", {
                                                            key: 4,
                                                            type: "button",
                                                            class: "btn sm secondary",
                                                            onClick: withModifiers(($event) => (openResult(t)), ["stop"])
                                                        }, "查看", 8, _hoisted_62)),
                                                createBaseVNode("button", {
                                                    type: "button",
                                                    class: "icon-btn",
                                                    title: "更多操作",
                                                    onClick: withModifiers(($event) => (toggleMenu($event, t.job)), ["stop"])
                                                }, [
                                                    createVNode(_sfc_main$8, {
                                                        name: "more",
                                                        size: 15
                                                    })
                                                ], 8, _hoisted_63),
                                                (openBlock(), createBlock(Teleport, { to: "body" }, [
                                                    (openMenuJob.value === t.job)
                                                        ? (openBlock(), createElementBlock("div", {
                                                            key: 0,
                                                            class: "dropdown-menu",
                                                            style: normalizeStyle({ position: 'fixed', top: menuPos.value.top + 'px', left: menuPos.value.left + 'px', right: 'auto', zIndex: 2000 }),
                                                            onClick: _cache[24] || (_cache[24] = withModifiers(() => { }, ["stop"]))
                                                        }, [
                                                            createVNode(_component_router_link, {
                                                                to: `/results/${encodeURIComponent(t.job)}`
                                                            }, {
                                                                default: withCtx(() => [...(_cache[66] || (_cache[66] = [
                                                                        createTextVNode("查看结果与诊断", -1)
                                                                    ]))]),
                                                                _: 1
                                                            }, 8, ["to"]),
                                                            createVNode(_component_router_link, {
                                                                to: `/quality/${encodeURIComponent(t.job)}`
                                                            }, {
                                                                default: withCtx(() => [...(_cache[67] || (_cache[67] = [
                                                                        createTextVNode("查看数据质量报告", -1)
                                                                    ]))]),
                                                                _: 1
                                                            }, 8, ["to"]),
                                                            createBaseVNode("button", {
                                                                type: "button",
                                                                onClick: ($event) => (openTaskDetail(t))
                                                            }, "五维状态与路径详情", 8, _hoisted_64),
                                                            _cache[70] || (_cache[70] = createBaseVNode("div", { class: "menu-sep" }, null, -1)),
                                                            createVNode(_component_router_link, {
                                                                to: `/workbench?copy_job=${encodeURIComponent(t.job)}&module=${t.module.toLowerCase()}`
                                                            }, {
                                                                default: withCtx(() => [...(_cache[68] || (_cache[68] = [
                                                                        createTextVNode(" 复制配置新建任务 ", -1)
                                                                    ]))]),
                                                                _: 1
                                                            }, 8, ["to"]),
                                                            (t.module === 'TSR')
                                                                ? (openBlock(), createBlock(_component_router_link, {
                                                                    key: 0,
                                                                    to: `/workbench?parent=${encodeURIComponent(t.job)}`
                                                                }, {
                                                                    default: withCtx(() => [...(_cache[69] || (_cache[69] = [
                                                                            createTextVNode(" 按父任务补齐缺额 ", -1)
                                                                        ]))]),
                                                                    _: 1
                                                                }, 8, ["to"]))
                                                                : createCommentVNode("v-if", true),
                                                            (t.outputJob)
                                                                ? (openBlock(), createElementBlock("button", {
                                                                    key: 1,
                                                                    type: "button",
                                                                    onClick: ($event) => (openDelivery([t.outputJob]))
                                                                }, "数据交付与导出", 8, _hoisted_65))
                                                                : createCommentVNode("v-if", true),
                                                            (t.source)
                                                                ? (openBlock(), createElementBlock("button", {
                                                                    key: 2,
                                                                    type: "button",
                                                                    onClick: ($event) => { unref(ui).copyText(t.source, '源数据路径'); openMenuJob.value = ''; }
                                                                }, " 复制源数据路径 ", 8, _hoisted_66))
                                                                : createCommentVNode("v-if", true),
                                                            (t.state === 'running' || t.state === 'queued' || t.state === 'paused')
                                                                ? (openBlock(), createElementBlock("button", {
                                                                    key: 3,
                                                                    type: "button",
                                                                    onClick: ($event) => (onTogglePause(t))
                                                                }, toDisplayString(t.state === "paused" ? "继续运行任务" : "暂停任务"), 9, _hoisted_67))
                                                                : createCommentVNode("v-if", true),
                                                            (t.module === 'CLEAN' && (t.state === 'running' || t.state === 'paused'))
                                                                ? (openBlock(), createElementBlock("button", {
                                                                    key: 4,
                                                                    type: "button",
                                                                    onClick: ($event) => (onStopCleanEarly(t))
                                                                }, " 截停并归档已产出帧 ", 8, _hoisted_68))
                                                                : createCommentVNode("v-if", true),
                                                            (t.module === 'TSR' && t.state === 'running')
                                                                ? (openBlock(), createElementBlock("button", {
                                                                    key: 5,
                                                                    type: "button",
                                                                    onClick: ($event) => (stopBatchTask(t))
                                                                }, " 停止批量渲染 ", 8, _hoisted_69))
                                                                : createCommentVNode("v-if", true),
                                                            _cache[71] || (_cache[71] = createBaseVNode("div", { class: "menu-sep" }, null, -1)),
                                                            createBaseVNode("button", {
                                                                type: "button",
                                                                onClick: ($event) => (toggleArchive(t))
                                                            }, toDisplayString(t.archived ? "取消归档" : "归档"), 9, _hoisted_70),
                                                            (t.state !== 'running' && t.state !== 'queued' && (t.module !== 'CLIP' || t.state === 'paused' || t.state === 'done' || t.state === 'failed'))
                                                                ? (openBlock(), createElementBlock("button", {
                                                                    key: 6,
                                                                    type: "button",
                                                                    style: { "color": "var(--danger)" },
                                                                    onClick: ($event) => (deleteSelectedTasks([t.job]))
                                                                }, " 删除任务 ", 8, _hoisted_71))
                                                                : createCommentVNode("v-if", true)
                                                        ], 4))
                                                        : createCommentVNode("v-if", true)
                                                ]))
                                            ]))
                                    ])
                                ], 10, _hoisted_30));
                            }), 128)),
                            (!filtered.value.length)
                                ? (openBlock(), createElementBlock("tr", _hoisted_72, [
                                    createBaseVNode("td", _hoisted_73, toDisplayString(unref(store).loading ? "加载中…" : "暂无任务"), 1)
                                ]))
                                : createCommentVNode("v-if", true)
                        ])
                    ])
                ]),
                createBaseVNode("div", _hoisted_74, [
                    createBaseVNode("span", null, [
                        _cache[74] || (_cache[74] = createTextVNode(" 共 ", -1)),
                        createBaseVNode("b", null, toDisplayString(filtered.value.length), 1),
                        createTextVNode(" 条任务 · 当前第 " + toDisplayString(page.value) + " / " + toDisplayString(pageCount.value) + " 页（每页 " + toDisplayString(pageSize) + " 条） ", 1)
                    ]),
                    createBaseVNode("div", _hoisted_75, [
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn sm ghost",
                            disabled: page.value <= 1,
                            onClick: _cache[26] || (_cache[26] = ($event) => (page.value = Math.max(1, page.value - 1)))
                        }, " 上一页 ", 8, _hoisted_76),
                        createBaseVNode("button", {
                            type: "button",
                            class: "btn sm ghost",
                            disabled: page.value >= pageCount.value,
                            onClick: _cache[27] || (_cache[27] = ($event) => (page.value = Math.min(pageCount.value, page.value + 1)))
                        }, " 下一页 ", 8, _hoisted_77)
                    ])
                ]),
                createCommentVNode(" 右侧滑出任务详情抽屉 (§8.1 五维独立状态 + 可读重命名 + 缺额补齐) "),
                createVNode(_sfc_main$7, {
                    open: deliveryOpen.value,
                    title: "数据交付",
                    subtitle: deliverySelection.value.length ? '选中 ' + deliverySelection.value.length + ' 项仿真产出' : '交付任务记录',
                    onClose: _cache[30] || (_cache[30] = ($event) => (deliveryOpen.value = false))
                }, {
                    default: withCtx(() => [
                        (deliverySelection.value.length)
                            ? (openBlock(), createElementBlock("div", _hoisted_78, [
                                _cache[76] || (_cache[76] = createBaseVNode("label", null, "目标目录", -1)),
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[28] || (_cache[28] = ($event) => ((deliveryPath).value = $event)),
                                    style: { "width": "100%", "margin": "8px 0" },
                                    placeholder: "/mnt/Data_Platform/delivery 或网盘路径"
                                }, null, 512), [
                                    [vModelText, deliveryPath.value]
                                ]),
                                _cache[77] || (_cache[77] = createBaseVNode("label", null, "交付模式", -1)),
                                withDirectives(createBaseVNode("select", {
                                    "onUpdate:modelValue": _cache[29] || (_cache[29] = ($event) => ((deliveryMode).value = $event)),
                                    style: { "width": "100%", "margin": "8px 0" }
                                }, [...(_cache[75] || (_cache[75] = [
                                        createBaseVNode("option", { value: "preview" }, "预览包", -1),
                                        createBaseVNode("option", { value: "formal" }, "正式训练包（后端预检）", -1),
                                        createBaseVNode("option", { value: "camera" }, "正式交付 · 单相机专项", -1)
                                    ]))], 512), [
                                    [vModelSelect, deliveryMode.value]
                                ]),
                                (deliveryMode.value === 'camera')
                                    ? (openBlock(), createElementBlock("p", _hoisted_79, "仅用于标牌检测、单相机三维目标或车道线分割。逐帧校验原始标注和仿真结果，不含合成雷达回波。"))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_80, toDisplayString(deliverySelection.value.join('、')), 1),
                                createBaseVNode("button", {
                                    class: "btn",
                                    disabled: deliveryBusy.value,
                                    style: { "margin-top": "12px" },
                                    onClick: submitDelivery
                                }, toDisplayString(deliveryBusy.value ? '提交中…' : '提交交付任务'), 9, _hoisted_81)
                            ]))
                            : createCommentVNode("v-if", true),
                        (openBlock(true), createElementBlock(Fragment, null, renderList(unref(store).deliveryJobs, (j) => {
                            return (openBlock(), createElementBlock("section", {
                                key: j.id,
                                class: "panel",
                                style: { "padding": "12px", "margin-top": "10px" }
                            }, [
                                createBaseVNode("strong", null, toDisplayString(j.state === 'done' ? '已完成' : j.state === 'failed' ? '失败' : j.state === 'running' ? '处理中' : '排队中') + " · " + toDisplayString(j.results.length) + " / " + toDisplayString(j.items.length), 1),
                                createBaseVNode("div", _hoisted_82, toDisplayString(j.target) + "/delivery_" + toDisplayString(j.id), 1),
                                (j.error)
                                    ? (openBlock(), createElementBlock("small", _hoisted_83, toDisplayString(j.error), 1))
                                    : createCommentVNode("v-if", true)
                            ]));
                        }), 128)),
                        (!deliverySelection.value.length && !unref(store).deliveryJobs.length)
                            ? (openBlock(), createElementBlock("p", _hoisted_84, "请在任务列表勾选仿真产出后提交交付。"))
                            : createCommentVNode("v-if", true)
                    ]),
                    _: 1
                }, 8, ["open", "subtitle"]),
                createVNode(_sfc_main$7, {
                    open: Boolean(selectedJob.value),
                    title: selectedTaskRow.value?.displayName || selectedJob.value,
                    subtitle: selectedJob.value,
                    width: "560px",
                    onClose: _cache[34] || (_cache[34] = ($event) => (selectedJob.value = ''))
                }, {
                    footer: withCtx(() => [
                        createVNode(_component_router_link, {
                            class: "btn ghost",
                            to: `/workbench?copy_job=${encodeURIComponent(selectedJob.value)}&module=${(selectedTaskRow.value?.module || 'tsr').toLowerCase()}`
                        }, {
                            default: withCtx(() => [...(_cache[97] || (_cache[97] = [
                                    createTextVNode(" 复制配置重跑 ", -1)
                                ]))]),
                            _: 1
                        }, 8, ["to"]),
                        createVNode(_component_router_link, {
                            class: "btn secondary",
                            to: `/quality/${encodeURIComponent(selectedJob.value)}`
                        }, {
                            default: withCtx(() => [...(_cache[98] || (_cache[98] = [
                                    createTextVNode(" 数据质量报告 ", -1)
                                ]))]),
                            _: 1
                        }, 8, ["to"]),
                        createVNode(_component_router_link, {
                            class: "btn",
                            to: `/results/${encodeURIComponent(selectedJob.value)}`
                        }, {
                            default: withCtx(() => [...(_cache[99] || (_cache[99] = [
                                    createTextVNode(" 打开结果与诊断查看器 ", -1)
                                ]))]),
                            _: 1
                        }, 8, ["to"])
                    ]),
                    default: withCtx(() => [
                        createBaseVNode("section", _hoisted_85, [
                            _cache[78] || (_cache[78] = createBaseVNode("label", { class: "field-label" }, "可读任务名称（原始 ID 永久保留用于溯源）", -1)),
                            createBaseVNode("div", _hoisted_86, [
                                withDirectives(createBaseVNode("input", {
                                    "onUpdate:modelValue": _cache[31] || (_cache[31] = ($event) => ((editingName).value = $event)),
                                    placeholder: "输入便于团队识别的任务名称…"
                                }, null, 512), [
                                    [vModelText, editingName.value]
                                ]),
                                createBaseVNode("button", {
                                    type: "button",
                                    class: "btn secondary",
                                    disabled: savingName.value,
                                    onClick: saveCustomName
                                }, " 保存名称 ", 8, _hoisted_87)
                            ])
                        ]),
                        createBaseVNode("section", _hoisted_88, [
                            _cache[85] || (_cache[85] = createBaseVNode("h2", null, "五个独立生产与交付状态", -1)),
                            (unref(store).detailLoading && !selectedDetail.value)
                                ? (openBlock(), createElementBlock("div", _hoisted_89, "正在读取任务详情…"))
                                : (openBlock(), createElementBlock("div", _hoisted_90, [
                                    createBaseVNode("div", _hoisted_91, [
                                        _cache[79] || (_cache[79] = createBaseVNode("span", null, "1. 运行状态", -1)),
                                        createBaseVNode("div", null, [
                                            createBaseVNode("span", {
                                                class: normalizeClass(["badge", selectedDetail.value?.statuses?.run || selectedTaskRow.value?.state || 'neutral'])
                                            }, toDisplayString(stateCn(selectedDetail.value?.statuses?.run || selectedTaskRow.value?.state)), 3)
                                        ])
                                    ]),
                                    createBaseVNode("div", _hoisted_92, [
                                        _cache[80] || (_cache[80] = createBaseVNode("span", null, "2. 配额状态", -1)),
                                        createBaseVNode("div", null, [
                                            createBaseVNode("span", {
                                                class: normalizeClass(["badge", selectedDetail.value?.statuses?.quota || 'neutral'])
                                            }, toDisplayString(stateCn(selectedDetail.value?.statuses?.quota)), 3)
                                        ])
                                    ]),
                                    createBaseVNode("div", _hoisted_93, [
                                        _cache[81] || (_cache[81] = createBaseVNode("span", null, "3. 质量状态", -1)),
                                        createBaseVNode("div", null, [
                                            createBaseVNode("span", {
                                                class: normalizeClass(["badge", selectedDetail.value?.statuses?.quality || 'neutral'])
                                            }, toDisplayString(stateCn(selectedDetail.value?.statuses?.quality)), 3)
                                        ])
                                    ]),
                                    createBaseVNode("div", _hoisted_94, [
                                        _cache[82] || (_cache[82] = createBaseVNode("span", null, "4. 标注状态", -1)),
                                        createBaseVNode("div", null, [
                                            createBaseVNode("span", {
                                                class: normalizeClass(["badge", selectedDetail.value?.statuses?.annotation || 'neutral'])
                                            }, toDisplayString(stateCn(selectedDetail.value?.statuses?.annotation)), 3)
                                        ])
                                    ]),
                                    createBaseVNode("div", _hoisted_95, [
                                        _cache[83] || (_cache[83] = createBaseVNode("span", null, "5. 交付状态", -1)),
                                        createBaseVNode("div", null, [
                                            createBaseVNode("span", _hoisted_96, toDisplayString(stateCn(selectedDetail.value?.statuses?.delivery || "not_exported")), 1)
                                        ])
                                    ]),
                                    createBaseVNode("div", _hoisted_97, [
                                        _cache[84] || (_cache[84] = createBaseVNode("span", null, "正式训练资格", -1)),
                                        createBaseVNode("div", null, [
                                            createBaseVNode("span", {
                                                class: normalizeClass(["badge", selectedDetail.value?.training_eligible ? 'success' : 'warn'])
                                            }, toDisplayString(selectedDetail.value?.training_eligible ? "符合训练准入" : "受限 / 需人工复核"), 3)
                                        ])
                                    ])
                                ]))
                        ]),
                        createBaseVNode("section", _hoisted_98, [
                            _cache[96] || (_cache[96] = createBaseVNode("h2", null, "版本快照与数据追溯", -1)),
                            createBaseVNode("div", _hoisted_99, [
                                createBaseVNode("div", _hoisted_100, [
                                    _cache[86] || (_cache[86] = createBaseVNode("span", null, "算法 / 渲染器版本", -1)),
                                    createBaseVNode("b", _hoisted_101, toDisplayString(selectedDetail.value?.version || selectedDetail.value?.renderer || "平台默认版本"), 1)
                                ]),
                                createBaseVNode("div", _hoisted_102, [
                                    _cache[87] || (_cache[87] = createBaseVNode("span", null, "国家 / 数据集模板", -1)),
                                    createBaseVNode("b", null, toDisplayString(unref(countryLabel)(selectedDetail.value?.country || selectedTaskRow.value?.country)) + " · " + toDisplayString(selectedDetail.value?.dataset || "常规任务"), 1)
                                ]),
                                createBaseVNode("div", _hoisted_103, [
                                    _cache[88] || (_cache[88] = createBaseVNode("span", null, "有效图片 / 帧数", -1)),
                                    createBaseVNode("b", _hoisted_104, toDisplayString(selectedDetail.value?.n ?? selectedTaskRow.value?.frames ?? "—"), 1)
                                ]),
                                createBaseVNode("div", _hoisted_105, [
                                    _cache[89] || (_cache[89] = createBaseVNode("span", null, "自动质检通过率", -1)),
                                    createBaseVNode("b", _hoisted_106, toDisplayString(pct(selectedDetail.value?.auto_qc_rate)), 1)
                                ]),
                                (selectedDetail.value?.targets_planned != null)
                                    ? (openBlock(), createElementBlock("div", _hoisted_107, [
                                        _cache[90] || (_cache[90] = createBaseVNode("span", null, "目标配额 (实际 / 计划)", -1)),
                                        createBaseVNode("b", _hoisted_108, toDisplayString(selectedDetail.value.targets_actual ?? 0) + " / " + toDisplayString(selectedDetail.value.targets_planned), 1)
                                    ]))
                                    : createCommentVNode("v-if", true),
                                (selectedDetail.value?.quota_gap != null)
                                    ? (openBlock(), createElementBlock("div", _hoisted_109, [
                                        _cache[91] || (_cache[91] = createBaseVNode("span", null, "配额缺口", -1)),
                                        createBaseVNode("b", {
                                            class: "mono",
                                            style: normalizeStyle({ color: selectedDetail.value.quota_gap > 0 ? 'var(--warn)' : 'var(--success)' })
                                        }, toDisplayString(selectedDetail.value.quota_gap), 5)
                                    ]))
                                    : createCommentVNode("v-if", true),
                                (selectedDetail.value?.parent_job_id || selectedTaskRow.value?.parent_job)
                                    ? (openBlock(), createElementBlock("div", _hoisted_110, [
                                        _cache[92] || (_cache[92] = createBaseVNode("span", null, "关联父任务", -1)),
                                        createBaseVNode("b", _hoisted_111, toDisplayString(selectedDetail.value?.parent_job_id || selectedTaskRow.value?.parent_job), 1)
                                    ]))
                                    : createCommentVNode("v-if", true),
                                createBaseVNode("div", _hoisted_112, [
                                    _cache[93] || (_cache[93] = createBaseVNode("span", null, "源数据路径", -1)),
                                    createBaseVNode("div", _hoisted_113, [
                                        createBaseVNode("b", _hoisted_114, toDisplayString(selectedDetail.value?.source_root || selectedDetail.value?.source_path || selectedTaskRow.value?.source || "—"), 1),
                                        (selectedDetail.value?.source_root || selectedTaskRow.value?.source)
                                            ? (openBlock(), createElementBlock("button", {
                                                key: 0,
                                                type: "button",
                                                class: "icon-btn",
                                                title: "复制路径",
                                                onClick: _cache[32] || (_cache[32] = ($event) => (unref(ui).copyText(String(selectedDetail.value?.source_root || selectedTaskRow.value?.source), '数据路径')))
                                            }, [
                                                createVNode(_sfc_main$8, {
                                                    name: "copy",
                                                    size: 13
                                                })
                                            ]))
                                            : createCommentVNode("v-if", true)
                                    ])
                                ])
                            ]),
                            (selectedTaskRow.value?.error)
                                ? (openBlock(), createElementBlock("div", _hoisted_115, [
                                    createVNode(_sfc_main$8, {
                                        name: "alert",
                                        size: 15
                                    }),
                                    createBaseVNode("span", _hoisted_116, toDisplayString(selectedTaskRow.value.error), 1),
                                    createBaseVNode("button", {
                                        type: "button",
                                        class: "link-btn",
                                        onClick: _cache[33] || (_cache[33] = ($event) => (unref(ui).copyText(selectedTaskRow.value.error || '', '错误信息')))
                                    }, "复制")
                                ]))
                                : createCommentVNode("v-if", true),
                            createCommentVNode(" 缺额明细与一键补齐 "),
                            (selectedDetail.value?.quota_shortfall && Object.keys(selectedDetail.value.quota_shortfall).length)
                                ? (openBlock(), createElementBlock("div", _hoisted_117, [
                                    createBaseVNode("div", _hoisted_118, [
                                        _cache[95] || (_cache[95] = createBaseVNode("span", { class: "muted" }, "缺额类别明细：", -1)),
                                        createVNode(_component_router_link, {
                                            class: "btn sm secondary",
                                            to: `/workbench?parent=${encodeURIComponent(selectedJob.value)}`
                                        }, {
                                            default: withCtx(() => [...(_cache[94] || (_cache[94] = [
                                                    createTextVNode(" 前往工作台补齐缺额 ", -1)
                                                ]))]),
                                            _: 1
                                        }, 8, ["to"])
                                    ]),
                                    createBaseVNode("div", _hoisted_119, [
                                        (openBlock(true), createElementBlock(Fragment, null, renderList(selectedDetail.value.quota_shortfall, (gap, cls) => {
                                            return (openBlock(), createElementBlock("span", {
                                                key: cls,
                                                class: "badge warn mono"
                                            }, toDisplayString(cls) + ": -" + toDisplayString(gap), 1));
                                        }), 128))
                                    ])
                                ]))
                                : createCommentVNode("v-if", true)
                        ])
                    ]),
                    _: 1
                }, 8, ["open", "title", "subtitle"])
            ]));
        };
    }
});

const router = createRouter({
    history: createWebHistory("/v2/"),
    routes: [
        { path: "/", redirect: "/warehouse" },
        {
            path: "/cleaning",
            name: "cleaning",
            component: () => import('./DataCleaningView-CZIi4wML.js'),
        },
        { path: "/workbench/prepare", component: () => import('./ProductionPreparation-D9S3o9iM.js') },
        { path: "/workbench", name: "workbench", component: _sfc_main$1 },
        { path: "/tasks", name: "tasks", component: _sfc_main },
        {
            path: "/delivery",
            name: "delivery",
            redirect: to => ({ path: "/tasks", query: { ...to.query, delivery: "1" } }),
        },
        {
            path: "/warehouse",
            name: "warehouse",
            component: () => import('./WarehouseView-BrKACGQr.js'),
        },
        {
            path: "/library",
            name: "library",
            component: () => import('./AssetLibraryView-CPQbATfA.js'),
        },
        {
            path: "/studio",
            name: "studio",
            component: () => import('./AssetStudioView-Mxrer_XQ.js'),
        },
        {
            path: "/settings",
            name: "settings",
            component: () => import('./SystemSettingsView-izLIbEDc.js'),
        },
        {
            path: "/results/:job",
            name: "result",
            component: () => import('./ResultView-Bn42s34w.js'),
        },
        {
            path: "/quality/:job",
            name: "quality",
            component: () => import('./QualityReportView-fyYJEagu.js'),
        },
    ],
});
router.beforeEach(({ path, query }) => {
    if (path === "/warehouse" && query.tab === "clips")
        return { path: "/cleaning", query };
    if (path === "/cleaning") {
        if (query.tab === "analytics")
            return { path: "/warehouse", query: { ...query, tab: "real" } };
        if (query.pool_id || query.selection || query.create || (query.project && !query.tab))
            return { path: "/workbench/prepare", query };
    }
});

createApp(_sfc_main$4).use(createPinia()).use(router).mount("#app");

export { _sfc_main$7 as A, withModifiers as B, resolveComponent as C, createTextVNode as D, normalizeStyle as E, Fragment as F, lastProject as G, withKeys as H, vShow as I, snapshot as J, dimsUrl as K, rememberProject as L, projects as M, pools as N, useAssetsStore as O, _sfc_main$2 as P, readableTsrCategory as Q, readableObjGroup as R, resolveDynamicComponent as S, nextTick as T, buildDefaultTaskName as U, isRef as V, _sfc_main$8 as _, useRoute as a, createBaseVNode as b, createElementBlock as c, defineComponent as d, unref as e, createCommentVNode as f, createBlock as g, defineAsyncComponent as h, computed as i, useUiStore as j, onMounted as k, onUnmounted as l, createVNode as m, normalizeClass as n, openBlock as o, renderList as p, withDirectives as q, ref as r, vModelText as s, toDisplayString as t, useRouter as u, vModelSelect as v, watch as w, createStaticVNode as x, vModelCheckbox as y, withCtx as z };
