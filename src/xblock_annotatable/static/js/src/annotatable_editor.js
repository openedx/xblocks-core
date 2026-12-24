/*
The name must not be `XMLEditingDescriptor`: the platform defines a global with that name for
other blocks' XML editors (xmodule/js/src/raw/edit/xml.js), and this file would replace it.
*/
function AnnotatableEditor(runtime, element) {
    var saveButtonSelector = '.save-button';
    var cancelButtonSelector = '.cancel-button';
    var editBoxSelector = '.edit-box';
    var displayNameSelector = '.setting-input[name="display_name"]';
    var clearButtonSelector = '.setting-clear';
    var _debug = false;

    /*
    Use this block's translation catalog (window.XBlockAnnotatableI18N, loaded by the
    block's view) and fall back to the platform's global catalog.
    */
    function gettext(msgid) {
        var catalog = window.XBlockAnnotatableI18N || window;
        return catalog.gettext ? catalog.gettext(msgid) : msgid;
    }

    var el = element;

    var textarea = $(editBoxSelector, el)[0];
    if (!textarea) {
        console.error('Error: Textarea with class "edit-box" not found.');
        return;
    }

    /*
    Studio pages load CodeMirror, like for the built-in block's XML editor. The v2 content
    library editor page (xblock_v2/xblock_iframe.html) doesn't, so use the plain textarea there.
    */
    var editBox = window.CodeMirror ? CodeMirror.fromTextArea(textarea, {
        mode: 'xml',
        lineNumbers: true,
        lineWrapping: true
    }) : plainTextEditor(textarea);

    function plainTextEditor(box) {
        return {
            getValue: function() { return box.value; },
            refresh: function() {}
        };
    }

    if (_debug) {
        console.log('loaded AnnotatableEditor');
    }

    var $displayName = $(displayNameSelector, el);
    var $clearButton = $(clearButtonSelector, el);
    /*
    How the author changed the Display Name: null (not changed, so it isn't sent, like the
    built-in Settings tab, which sends only changed fields), 'edited' or 'cleared'.
    */
    var displayNameChange = null;
    // The list holding the "Editor" and "Settings" buttons.
    var modesList = null;

    function init() {
        initModes();
        initEvents();
    }

    function initEvents() {
        $(saveButtonSelector, el).on('click', onClickSave);
        $(cancelButtonSelector, el).on('click', onClickCancel);
        $displayName.on('input', onDisplayNameInput);
        $clearButton.on('click', onClickClear);
    }

    /*
    Add "Editor" and "Settings" buttons, like the built-in block's raw XML editor. In Studio
    they go in the edit modal's header, with the same markup as Studio's own mode buttons
    (cms/templates/js/editor-mode-button.underscore), so Studio styles and highlights them.
    Elsewhere (e.g. the workbench) they show above the editor.
    */
    function initModes() {
        var $header = $(el).closest('.modal-window').find('.modal-header');
        var $modes = $header.find('.editor-modes');
        if ($modes.length === 1) {
            initTitleButton($header.find('.modal-window-title'));
        } else {
            $modes = $('.annotatable-editor-modes', el).prop('hidden', false);
        }
        $modes.empty();
        [['editor', gettext('Editor')], ['settings', gettext('Settings')]].forEach(function(mode) {
            var $item = $('<li class="action-item"></li>').attr('data-mode', mode[0]);
            $('<a href="#"></a>').addClass(mode[0] + '-button').text(mode[1])
                .on('click', function(e) {
                    e.preventDefault();
                    selectMode(mode[0]);
                })
                .appendTo($item);
            $modes.append($item);
        });
        modesList = $modes;
        selectMode('editor');
    }

    /*
    Add Studio's "Edit Title" button next to the modal's title, like the built-in block got
    (cms/templates/js/edit-title-button.underscore). Studio's edit modal handles its click.
    Studio sets the title text after this editor initializes, so add the button after it.
    */
    function initTitleButton($title) {
        setTimeout(function() {
            var $button, title;
            if ($title.length !== 1 || $title.find('.title-edit-button').length) {
                return;
            }
            title = $title.text().trim();
            $button = $('<button class="btn-default action-edit title-edit-button"></button>')
                .attr('data-tooltip', gettext('Edit Title'))
                .append('<span class="icon fa fa-pencil" aria-hidden="true"></span>')
                .append($('<span class="sr"></span>').text(' ' + gettext('Edit Title')));
            $title.empty()
                .append($('<span class="modal-button-title"></span>').text(title))
                .append(' ', $button);
        }, 0);
    }

    function selectMode(mode) {
        setActive($('.wrapper-comp-editor', el), mode === 'editor');
        setActive($('.wrapper-comp-settings', el), mode === 'settings');
        if (modesList) {
            modesList.find('a').removeClass('is-set').removeAttr('aria-current');
            modesList.find('.' + mode + '-button').addClass('is-set').attr('aria-current', 'true');
        }
        if (mode === 'editor') {
            // CodeMirror can't measure itself while hidden.
            editBox.refresh();
        }
    }

    function setActive($pane, isActive) {
        $pane.toggleClass('is-active', isActive).toggleClass('is-inactive', !isActive);
    }

    function onDisplayNameInput() {
        displayNameChange = 'edited';
        // Like Studio's Settings tab (cms/static/js/views/abstract_editor.js).
        $displayName.closest('.comp-setting-entry').addClass('is-set');
        $clearButton.removeClass('inactive').addClass('active');
    }

    function onClickClear(e) {
        e.preventDefault();
        displayNameChange = 'cleared';
        $displayName.val($displayName.data('default-value'));
        $displayName.closest('.comp-setting-entry').removeClass('is-set');
        $clearButton.removeClass('active').addClass('inactive');
    }

    function onClickSave(e) {
        e.preventDefault();
        submit();
    }

    function onClickCancel(e) {
        e.preventDefault();
        closeEditor();
    }

    function save() {
        var data = {data: editBox.getValue()};
        if (displayNameChange) {
            // null resets the Display Name to its default, like Studio's "Clear" button.
            data.display_name = displayNameChange === 'cleared' ? null : $displayName.val();
        }
        return data;
    }

    function submit() {
        var handlerUrl = runtime.handlerUrl(el, 'submit_studio_edits');
        runtime.notify('save', {state: 'start', message: gettext('Saving...')});
        var data = save();

        $.ajax({
            type: 'POST',
            url: handlerUrl,
            data: JSON.stringify(data),
            dataType: 'json',
            success: function(response) {
                runtime.notify('save', {state: 'end'});
            }
        }).fail(function(jqXHR) {
            var message = gettext('There was an issue saving the settings. Please try again.');
            runtime.notify('error', {title: gettext('Unable to save'), message: message});
        });
    }

    function closeEditor() {
        runtime.notify('cancel', {});
    }

    init();
}
