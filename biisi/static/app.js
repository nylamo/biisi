// Archive filter (no external requests, no tracking)
(function () {
  var f = document.getElementById("filter");
  if (!f) return;
  var items = Array.prototype.slice.call(document.querySelectorAll("ul.archive li"));
  var count = document.getElementById("count"), word = count ? count.textContent.replace(/^\d+\s*/, "") : "";
  f.addEventListener("input", function () {
    var q = f.value.trim().toLowerCase(), n = 0;
    items.forEach(function (li) { var ok = !q || li.getAttribute("data-q").indexOf(q) >= 0; li.hidden = !ok; if (ok) n++; });
    document.querySelectorAll("main h2").forEach(function (h) {
      var ul = h.nextElementSibling; if (!ul) return;
      h.hidden = !Array.prototype.some.call(ul.children, function (li) { return !li.hidden; });
    });
    if (count) count.textContent = n + " " + word;
  });
})();
// Only one player at a time
document.addEventListener("play", function (ev) {
  document.querySelectorAll("audio").forEach(function (a) { if (a !== ev.target) a.pause(); });
}, true);
