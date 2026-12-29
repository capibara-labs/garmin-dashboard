// /admin/panel: search and sort the people, show them all, and read a day of the chart under the pointer.
(() => {
  const body = document.querySelector("[data-rows]");
  const search = document.querySelector("[data-search]");
  const all = document.querySelector("[data-all]");
  if (!body || !search) {
    return;
  }
  const rows = Array.from(body.rows);
  const top = Number(body.dataset.top);
  let expanded = !all;

  const show = () => {
    const wanted = search.value.trim().toLowerCase();
    rows.forEach((row, index) => {
      row.hidden = wanted ? !row.dataset.text.includes(wanted) : !expanded && index >= top;
    });
    if (all) {
      all.hidden = expanded || Boolean(wanted);
    }
  };
  search.addEventListener("input", show);
  all?.addEventListener("click", () => {
    expanded = true;
    show();
  });

  const compare = (first, second) => first.localeCompare(second, undefined, { numeric: true });
  for (const button of document.querySelectorAll("[data-sort]")) {
    const head = button.parentElement;
    button.addEventListener("click", () => {
      const down = head.getAttribute("aria-sort") !== "descending";
      for (const other of head.parentElement.children) {
        other.removeAttribute("aria-sort");
      }
      head.setAttribute("aria-sort", down ? "descending" : "ascending");
      const value = (row) => row.cells[head.cellIndex].dataset.v;
      rows.sort((first, second) => (down ? -1 : 1) * compare(value(first), value(second)));
      body.append(...rows);
      show();
    });
  }
})();

(() => {
  const chart = document.querySelector("[data-chart]");
  const readout = document.querySelector("[data-readout]");
  if (!chart || !readout) {
    return;
  }
  const today = readout.textContent;
  let current = null;
  const read = (event) => {
    const column = document.elementFromPoint(event.clientX, chart.getBoundingClientRect().bottom - 4)?.closest(".panel-col");
    if (!column || column === current) {
      return;
    }
    current?.classList.remove("on");
    current = column;
    column.classList.add("on");
    chart.classList.add("reading");
    readout.textContent = column.dataset.text;
  };
  const leave = () => {
    current?.classList.remove("on");
    current = null;
    chart.classList.remove("reading");
    readout.textContent = today;
  };
  chart.addEventListener("pointermove", read);
  chart.addEventListener("pointerdown", read);
  chart.addEventListener("pointerleave", leave);
})();
