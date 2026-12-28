// /empezar: the carousel scrolls by itself (CSS scroll-snap); this only keeps the dots and the bottom button in step with it,
// moves on «Siguiente» and offers «Conectar mi reloj» inside the native apps.
(function () {
  "use strict";
  var page = document.querySelector(".emp");
  var track = document.querySelector(".emp-pista");
  var nextButton = document.querySelector(".emp-siguiente");
  if (!page || !track || !nextButton) return;
  var slides = track.querySelectorAll(".emp-hoja");
  var dots = document.querySelectorAll(".emp-punto");
  var reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");

  function currentIndex() {
    var width = track.clientWidth;
    if (!width) return 0;
    return Math.round(track.scrollLeft / width);
  }

  function sync() {
    var index = currentIndex();
    dots.forEach(function (dot, position) {
      dot.classList.toggle("actual", position === index);
    });
    page.classList.toggle("en-ultima", index >= slides.length - 1);
  }

  nextButton.addEventListener("click", function () {
    var behavior = reducedMotion && reducedMotion.matches ? "auto" : "smooth";
    track.scrollTo({ left: (currentIndex() + 1) * track.clientWidth, behavior: behavior });
  });
  track.addEventListener("scroll", sync, { passive: true });
  window.addEventListener("resize", sync);
  page.classList.add("con-js");
  sync();

  var watchButton = document.querySelector(".emp-reloj");
  if (watchButton && window.AhiApp && window.AhiApp.conectarReloj) {
    watchButton.hidden = false;
    watchButton.addEventListener("click", function () {
      try {
        window.AhiApp.conectarReloj();
      } catch (error) {
        // no bridge after all: nothing to do
      }
    });
  }
})();
