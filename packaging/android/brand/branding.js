/* MoDocs names itself and offers no cloud service: documents stay on the device. */
var brandProductName = 'MoDocs';
var brandProductURL = 'https://iegy.net/modocs/';
var brandProductFAQURL = 'https://iegy.net/modocs/';
var brandCloudProviders = [];

/* On a phone: the words fill the screen when a document opens, and a selection brings the few buttons people need next to it. */
(function () {
	var bar, timer, follow;
	var arabic = /[?&]lang=ar/.test(location.search);
	var word = function (ar, en) { return arabic ? ar : en; };
	var send = function (command) { if (!(window.app.map._clip && window.app.map._clip.filterExecCopyPaste(command))) window.app.map.sendUnoCommand(command); };
	var buttons = [
		['✂', word('قص', 'Cut'), '.uno:Cut', true], ['⧉', word('نسخ', 'Copy'), '.uno:Copy', false], ['▣', word('لصق', 'Paste'), '.uno:Paste', true],
		['B', word('عريض', 'Bold'), '.uno:Bold', true], ['A+', word('أكبر', 'Larger'), '.uno:Grow', true], ['A−', word('أصغر', 'Smaller'), '.uno:Shrink', true],
		['▤', word('الكل', 'All'), '.uno:SelectAll', false]
	];

	function build() {
		bar = document.createElement('div');
		bar.id = 'modocs-bar';
		bar.setAttribute('role', 'toolbar');
		buttons.forEach(function (b) {
			var button = document.createElement('button'), sign = document.createElement('b'), name = document.createElement('span');
			sign.textContent = b[0]; name.textContent = b[1]; button.append(sign, name); button.dataset.edit = b[3];
			// The document must keep its focus, so the keyboard does not jump up and down.
			button.addEventListener('pointerdown', function (e) { e.preventDefault(); e.stopPropagation(); });
			button.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); send(b[2]); });
			bar.append(button);
		});
		document.body.append(bar);
	}

	// Above the selection when there is room, otherwise under it, and never outside the screen.
	function place() {
		var start = document.querySelector('.text-selection-handle-start'), end = document.querySelector('.text-selection-handle-end');
		var canvas = document.getElementById('document-canvas');
		if (!start || !end || !canvas || !bar) return;
		var a = start.getBoundingClientRect(), z = end.getBoundingClientRect(), page = canvas.getBoundingClientRect();
		var top = Math.min(a.top, z.top) - bar.offsetHeight - 34;
		if (top < page.top + 4) top = Math.min(Math.max(a.bottom, z.bottom) + 10, page.bottom - bar.offsetHeight - 6);
		bar.style.top = Math.max(page.top + 4, top) + 'px';
	}

	function changed(e) {
		clearTimeout(timer); clearInterval(follow);
		if (!bar) build();
		var on = e.active && window.touch.currentlyUsingTouchscreen() && !window.app.map._docLayer.isCalc();
		if (!on) { bar.classList.remove('shown'); return; }
		timer = setTimeout(function () {
			var edit = window.app.map.isEditMode();
			bar.querySelectorAll('[data-edit=true]').forEach(function (b) { b.hidden = !edit; });
			bar.classList.add('shown'); place();
			// The handles settle a moment later, and the page may scroll under the bar.
			follow = setInterval(place, 300);
		}, 250);
	}

	// A whole page across a phone makes letters too small to read, so the words fill the width and the margins stay outside.
	function fit(map) {
		var layout = window.app.activeDocument.activeLayout, wide = window.app.activeDocument.fileSize.pX, frame = layout.frameSize.pX;
		if (!wide || !frame) { setTimeout(function () { fit(map); }, 200); return; }
		layout.applyZoom(Math.floor(map.getZoom() + Math.log(frame / (wide * 0.8)) / Math.log(1.2)));
		setTimeout(function () {
			var now = window.app.activeDocument.activeLayout, extra = window.app.activeDocument.fileSize.pX - now.frameSize.pX;
			if (extra > 0) now.scroll(extra / 2 - now.scrollProperties.viewX, 0);
		}, 400);
	}

	function ready() {
		var map = window.app && window.app.map;
		if (!map || !map._docLoaded || !map._docLayer) { setTimeout(ready, 200); return; }
		map.on('textselectionchange', changed);
		// The bar steps aside while a handle is pulled, and returns where the selection ends up.
		document.addEventListener('touchmove', function () { if (bar) bar.classList.add('away'); }, { passive: true, capture: true });
		document.addEventListener('touchend', function () { if (bar) setTimeout(function () { place(); bar.classList.remove('away'); }, 300); }, { passive: true, capture: true });
		if (window.mode.isSmallScreenDevice() && map._docLayer.isWriter()) {
			fit(map);
			// Starting to edit puts the zoom back, and the keyboard changes the space.
			window.app.events.on('updatepermission', function (e) { if (e.detail.perm === 'edit') setTimeout(function () { fit(map); }, 900); });
		}
	}
	ready();
})();
