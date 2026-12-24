/*
 * Student view JS for the HTML XBlock.
 *
 * Ported from the built-in HTML block's display JS, removed from openedx-platform by
 * openedx/openedx-platform#38748 (Slash-n-Burn epic openedx/openedx-platform#37819):
 *   - xmodule/js/src/html/display.js     (HTMLModule: runs the steps below on render)
 *   - xmodule/js/src/javascript_loader.js (JavascriptLoader.executeModuleScripts)
 *   - xmodule/js/src/collapsible.js       (Collapsible)
 */
(function($) {
    'use strict';

    /*
     * The built-in block used the page's global gettext (xmodule/js/src/collapsible.js).
     */
    function gettext(msgid) {
        return typeof window.gettext === 'function' ? window.gettext(msgid) : msgid;
    }

    /*
     * Load each ".script_placeholder" in `el` by appending a <script> with its data-src to
     * <head>, then call `callback` once all of them have loaded. Unchanged from
     * xmodule/js/src/javascript_loader.js.
     */
    var JavascriptLoader = {
        executeModuleScripts: function(el, callback) {
            var callbackCalled, completed, completionHandlerGenerator, loaded, placeholders, i;
            if (!callback) {
                callback = null; // eslint-disable-line no-param-reassign
            }
            placeholders = el.find('.script_placeholder');
            if (placeholders.length === 0) {
                if (callback !== null) {
                    callback();
                }
                return [];
            }
            completed = [];
            for (i = 0; i < placeholders.length; i++) {
                completed.push(false);
            }
            callbackCalled = false;
            completionHandlerGenerator = function(index) {
                return function() {
                    var allComplete = true, j;
                    completed[index] = true;
                    for (j = 0; j < completed.length; j++) {
                        if (!completed[j]) {
                            allComplete = false;
                            break;
                        }
                    }
                    if (allComplete && !callbackCalled) {
                        callbackCalled = true;
                        if (callback !== null) {
                            return callback();
                        }
                    }
                    return undefined;
                };
            };
            // Keep a map of what sources we're loaded from, and don't do it twice.
            loaded = {};
            return placeholders.each(function(index, placeholder) {
                var s, src, srcEscaped;
                src = $(placeholder).attr('data-src');
                if (/^\s*(javascript|data|vbscript):/i.test(src)) {
                    console.warn('Blocked unsafe script source:', src); // eslint-disable-line no-console
                    completionHandlerGenerator(index)();
                    return $(placeholder).remove();
                }
                srcEscaped = String(src || '')
                    .replace(/</g, '%3C')
                    .replace(/>/g, '%3E');
                if (!(srcEscaped in loaded)) {
                    loaded[srcEscaped] = true;
                    s = document.createElement('script');
                    s.setAttribute('src', srcEscaped);
                    s.setAttribute('type', 'text/javascript');
                    s.onload = completionHandlerGenerator(index);
                    // Need to use the DOM elements directly or the scripts won't execute properly.
                    $('head')[0].appendChild(s);
                } else {
                    // just call the completion callback directly, without reloading the file
                    completionHandlerGenerator(index)();
                }
                return $(placeholder).remove();
            });
        }
    };

    /*
     * Collapsible content patterns. Same behavior as xmodule/js/src/collapsible.js, except
     * that the ".shortform-custom" link is built with jQuery's .text() instead of
     * edx.HtmlUtils, which the extracted block can't rely on being loaded.
     */
    var Collapsible = {
        setCollapsibles: function(el) {
            var linkTop = '<a href="#" class="full full-top">See full output</a>';
            var linkBottom = '<a href="#" class="full full-bottom">See full output</a>';

            // Standard longform + shortform pattern.
            el.find('.longform').hide();
            el.find('.shortform').append(linkTop, linkBottom); // xss-lint: disable=javascript-jquery-append

            // Custom longform + shortform text pattern. Set up each one individually.
            el.find('.shortform-custom').each(function(index, elt) {
                var openText = $(elt).data('open-text');
                var closeText = $(elt).data('close-text');
                var $link = $('<a href="#" class="full-custom"></a>').text(gettext(openText));
                $(elt).append($link); // xss-lint: disable=javascript-jquery-append
                $link.click(function(event) {
                    Collapsible.toggleFull(event, openText, closeText);
                });
            });

            // Collapsible pattern.
            el.find('.collapsible header + section').hide();

            // Set up triggers.
            el.find('.full').click(function(event) {
                Collapsible.toggleFull(event, 'See full output', 'Hide output');
            });
            el.find('.collapsible header a').click(Collapsible.toggleHint);
        },

        toggleFull: function(event, openText, closeText) {
            var $el, newText, parent;

            event.preventDefault();

            parent = $(event.target).parent();
            parent.siblings().slideToggle();
            parent.parent().toggleClass('open');

            newText = $(event.target).text() === openText ? closeText : openText;
            $el = $(event.target).hasClass('full') ? parent.find('.full') : $(event.target);
            $el.text(newText);
        },

        toggleHint: function(event) {
            event.preventDefault();

            $(event.target).parent().siblings().slideToggle();
            $(event.target).parent().parent().toggleClass('open');
        }
    };

    /*
     * XBlock initializer. Runs the same steps, in the same order, as the built-in
     * HTMLModule constructor, scoped to this block's element.
     */
    function HtmlBlock(runtime, element) {
        var $el = $(element);
        JavascriptLoader.executeModuleScripts($el);
        Collapsible.setCollapsibles($el);
        if (typeof MathJax !== 'undefined' && MathJax !== null
            && MathJax.startup && MathJax.startup.promise) {
            // typesetPromise is only defined once startup has finished.
            MathJax.startup.promise.then(function() {
                if (typeof MathJax.typesetPromise === 'function') {
                    MathJax.typesetPromise([element]);
                }
            });
        }
    }

    // Exposed for the JS specs.
    HtmlBlock.JavascriptLoader = JavascriptLoader;
    HtmlBlock.Collapsible = Collapsible;

    window.HtmlBlock = HtmlBlock;
}(jQuery));
