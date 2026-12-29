/* Arrow keys inside radio groups and tab lists, as screen reader and keyboard users expect:
   Tab goes to the chosen one, arrows move between them (WAI-ARIA Authoring Practices). */
(function () {
  "use strict";
  var GROUPS = "[role=radiogroup], [role=tablist]", ITEMS = "[role=radio], [role=tab]";

  function items(group) {
    return Array.prototype.filter.call(group.querySelectorAll(ITEMS), function (el) { return el.closest(GROUPS) === group && !el.disabled && el.offsetParent; });
  }
  function chosen(el) { return el.getAttribute("aria-checked") === "true" || el.getAttribute("aria-selected") === "true"; }
  function rove(group) {
    var list = items(group), on = list.filter(chosen)[0] || list[0];
    list.forEach(function (el) { el.tabIndex = el === on ? 0 : -1; });
  }

  document.addEventListener("focusin", function (e) {
    var group = e.target.closest && e.target.closest(GROUPS);
    if (group && e.target.matches(ITEMS)) rove(group);
  });
  document.addEventListener("keydown", function (e) {
    var step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1, Home: 0, End: 0 }[e.key];
    if (step === undefined || e.altKey || e.ctrlKey || e.metaKey || !e.target.matches || !e.target.matches(ITEMS)) return;
    var group = e.target.closest(GROUPS), list = group ? items(group) : [];
    if (list.length < 2) return;
    e.preventDefault();
    var at = e.key === "Home" ? 0 : e.key === "End" ? list.length - 1 : (list.indexOf(e.target) + step + list.length) % list.length;
    list[at].click();
    list[at].focus();
    setTimeout(function () { rove(group); }, 0);
  });
  document.addEventListener("DOMContentLoaded", function () {
    // After Alpine has set aria-checked and aria-selected.
    setTimeout(function () { document.querySelectorAll(GROUPS).forEach(rove); }, 300);
  });
})();
