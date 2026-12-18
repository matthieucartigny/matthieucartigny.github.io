// Simple fading image slider (replaces the old jQuery Cycle scripts, which no longer load)
document.addEventListener('DOMContentLoaded', function () {
  [['slider', 'prev', 'next'], ['slider2', 'prev2', 'next2']].forEach(function (s) {
    var box = document.getElementById(s[0]);
    if (!box) return;
    var imgs = box.getElementsByTagName('img');
    if (!imgs.length) return;
    for (var i = 0; i < imgs.length; i++) {
      var im = imgs[i];
      im.style.position = 'absolute';
      im.style.left = '0';
      im.style.top = '0';
      im.style.transition = 'opacity 0.8s';
      im.style.opacity = i === 0 ? '1' : '0';
    }
    var cur = 0, timer;
    function show(n) {
      imgs[cur].style.opacity = '0';
      cur = (n + imgs.length) % imgs.length;
      imgs[cur].style.opacity = '1';
    }
    function restart() {
      clearInterval(timer);
      timer = setInterval(function () { show(cur + 1); }, 5000);
    }
    var prev = document.getElementById(s[1]), next = document.getElementById(s[2]);
    if (prev) { prev.style.cursor = 'pointer'; prev.onclick = function () { show(cur - 1); restart(); }; }
    if (next) { next.style.cursor = 'pointer'; next.onclick = function () { show(cur + 1); restart(); }; }
    restart();
  });
});
