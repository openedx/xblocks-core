/*
 * Specs for the HtmlBlock initializer and script loader in `html.js`.
 */
describe('HtmlBlock', function() {
    'use strict';

    var SCRIPT_URL = '/base/spec/fixtures/placeholder_script.js';

    afterEach(function() {
        $('head script[src="' + SCRIPT_URL + '"]').remove();
        delete window.__htmlBlockSpecLoads;
        delete window.MathJax;
    });

    describe('initializer', function() {
        beforeEach(function() {
            setFixtures(
                '<div id="block">' +
                '<div class="shortform">short</div><div class="longform" id="inside-long">long</div>' +
                '<section class="collapsible"><header><a href="#" id="hint">Hint</a></header>' +
                '<section id="hint-body">hint body</section></section>' +
                '</div>' +
                '<div id="outside"><div class="longform" id="outside-long">outside</div></div>'
            );
        });

        it('sets up collapsibles inside its own element only', function() {
            HtmlBlock({}, $('#block')[0]);

            expect($('#inside-long')).toBeHidden();
            expect($('#block .shortform .full').length).toBe(2);
            expect($('#hint-body')).toBeHidden();
            expect($('#outside-long')).toBeVisible();
        });

        it('typesets MathJax on its element', function(done) {
            var element = $('#block')[0];
            window.MathJax = {
                startup: {promise: Promise.resolve()},
                typesetPromise: jasmine.createSpy('typesetPromise')
            };

            HtmlBlock({}, element);

            window.MathJax.startup.promise.then(function() {
                expect(window.MathJax.typesetPromise).toHaveBeenCalledWith([element]);
                done();
            });
        });

        it('typesets MathJax when typesetPromise appears only after startup', function(done) {
            var element = $('#block')[0];
            var typesetPromise = jasmine.createSpy('typesetPromise');
            var resolveStartup;
            window.MathJax = {
                startup: {promise: new Promise(function(resolve) { resolveStartup = resolve; })}
            };

            HtmlBlock({}, element);
            window.MathJax.typesetPromise = typesetPromise;
            resolveStartup();

            window.MathJax.startup.promise.then(function() {
                expect(typesetPromise).toHaveBeenCalledWith([element]);
                done();
            });
        });

        it('loads script placeholders inside its element', function(done) {
            $('#block').append('<div class="script_placeholder" data-src="' + SCRIPT_URL + '"></div>');

            HtmlBlock({}, $('#block')[0]);

            expect($('#block .script_placeholder').length).toBe(0);
            $('head script[src="' + SCRIPT_URL + '"]').on('load', function() {
                expect(window.__htmlBlockSpecLoads).toBe(1);
                done();
            });
        });
    });

    describe('JavascriptLoader.executeModuleScripts', function() {
        var JavascriptLoader = HtmlBlock.JavascriptLoader;

        it('calls the callback right away when there are no placeholders', function() {
            var callback = jasmine.createSpy('callback');

            JavascriptLoader.executeModuleScripts($('<div></div>'), callback);

            expect(callback).toHaveBeenCalled();
        });

        it('loads a repeated source once and calls the callback after it loads', function(done) {
            var $el = $(
                '<div>' +
                '<div class="script_placeholder" data-src="' + SCRIPT_URL + '"></div>' +
                '<div class="script_placeholder" data-src="' + SCRIPT_URL + '"></div>' +
                '</div>'
            );

            JavascriptLoader.executeModuleScripts($el, function() {
                expect(window.__htmlBlockSpecLoads).toBe(1);
                expect($('head script[src="' + SCRIPT_URL + '"]').length).toBe(1);
                expect($el.find('.script_placeholder').length).toBe(0);
                done();
            });
        });

        it('blocks javascript:, data: and vbscript: sources', function() {
            var callback = jasmine.createSpy('callback');
            var $el = $(
                '<div>' +
                '<div class="script_placeholder" data-src="javascript:void(0)"></div>' +
                '<div class="script_placeholder" data-src=" data:text/javascript,void(0)"></div>' +
                '<div class="script_placeholder" data-src="VBScript:x"></div>' +
                '</div>'
            );
            spyOn(console, 'warn');

            JavascriptLoader.executeModuleScripts($el, callback);

            expect(console.warn.calls.count()).toBe(3);
            expect($('head script[src*="void(0)"], head script[src*="VBScript"]').length).toBe(0);
            expect($el.find('.script_placeholder').length).toBe(0);
            expect(callback).toHaveBeenCalled();
        });
    });
});
