/* ==========================================================================
   BUTTER NOTE — ИНТЕРАКТИВНЫЙ СИМУЛЯТОР TELEGRAM-БОТА (6 ВЕТОК + UNISENDER)
   Работает на странице chatbot.html как на http://, так и по file://
   ========================================================================== */
(function () {
  'use strict';

  function pNum(key, fallback) {
    var src = window.BUTTER_NOTE_PRICES || {};
    var v = src[key] && src[key].value !== undefined ? Number(src[key].value) : fallback;
    return String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, '\u00A0') + (key === 'pilot_discount_percent' ? '%' : ' ₽');
  }

  var COLLECTIONS = {
    berry: {
      title: '«Ягодный вечер»',
      tag: '#ягодный_вечер',
      photo: 'images/bot-quest-berry.jpg',
      alt: 'Графическая карточка рецепта Ягодный вечер',
      recipe: 'Верх: Спелая черника (3 кап.) и малина (3 кап.)<br>Сердце: Ежевика (5 кап.) и лист смородины (4 кап.)<br>База: Мягкий сандал (4 кап.) и тёплая амбра (3 кап.)',
      tip: 'Идеально раскрывается в гостиной или на кухне на 5 палочках.'
    },
    spice: {
      title: '«Корица и дым»',
      tag: '#корица_и_дым',
      photo: 'images/bot-quest-spice.jpg',
      alt: 'Графическая карточка рецепта Корица и дым',
      recipe: 'Верх: Пряный бергамот (3 кап.)<br>Сердце: Цейлонская корица (5 кап.) и бархатный дым (4 кап.)<br>База: Стручок ванили (5 кап.) и светлый сандал (4 кап.)',
      tip: 'Лучше всего звучит в прихожей или зоне чтения с пледом.'
    },
    floral: {
      title: '«Голубая гортензия»',
      tag: '#голубая_гортензия',
      photo: 'images/bot-quest-floral.jpg',
      alt: 'Графическая карточка рецепта Голубая гортензия',
      recipe: 'Верх: Утренняя роса (4 кап.) и зелёный лист (2 кап.)<br>Сердце: Голубая гортензия (6 кап.) и антуриум (3 кап.)<br>База: Белый мускус (4 кап.) и светлый кедр (3 кап.)',
      tip: 'Воздушный шлейф для спальни или рабочего кабинета (3–4 палочки).'
    },
    cream: {
      title: '«Сливочная тишина»',
      tag: '#сливочная_тишина',
      photo: 'images/bot-quest-cream.jpg',
      alt: 'Графическая карточка рецепта Сливочная тишина',
      recipe: 'Верх: Миндальное молоко (3 кап.)<br>Сердце: Тёплое сливочное масло (6 кап.) и ирис (3 кап.)<br>База: Бобы тонка (5 кап.) и мадагаскарская ваниль (4 кап.)',
      tip: 'Мягкий антистресс-аккорд для спальни на 3–4 палочках.'
    }
  };

  function scoreQuest(q1, q2, q3) {
    var tally = { berry: 0, spice: 0, floral: 0, cream: 0 };
    [q1, q2, q3].forEach(function (k) {
      if (tally[k] !== undefined) tally[k] += 1;
    });
    var best = q1 && tally[q1] !== undefined ? q1 : 'berry';
    Object.keys(tally).forEach(function (k) {
      if (tally[k] > tally[best]) best = k;
    });
    return best;
  }

  function downloadGuideFile() {
    var txt = [
      'BUTTER NOTE («Нота Масла») — ГИД ИЗ TELEGRAM-БОТА',
      '==================================================',
      '1. Прихожая (5-6 палочек): малина, бергамот, кедр',
      '2. Гостиная (5 палочек): корица, ваниль, сливочное масло',
      '3. Спальня (3-4 палочки): голубая гортензия, миндаль, мускус',
      '4. Рабочий стол (3 палочки): утренняя роса, лист смородины',
      '5. Ванная (4 палочки): эвкалипт, антуриум, светлое дерево',
      '',
      'Промокод из чат-бота: NOTE15 (-15% на пилотную группу)'
    ].join('\n');
    var blob = new Blob([txt], { type: 'text/plain;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = 'butter-note-bot-guide.txt';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function initBotSimulator() {
    var chatLog = document.getElementById('tgChatLog');
    var kbBox = document.getElementById('tgInlineKb');
    var inputForm = document.getElementById('tgInputForm');
    var inputField = document.getElementById('tgUserInput');
    var typingEl = document.getElementById('tgTyping');
    var resetBtn = document.getElementById('tgResetBtn');
    var simTriggerBtn = document.getElementById('sim24hTriggerBtn');

    var inspTrigger = document.getElementById('inspectorTrigger');
    var inspBranch = document.getElementById('inspectorBranch');
    var inspTags = document.getElementById('inspectorTags');
    var inspVars = document.getElementById('inspectorVars');
    var inspQueue = document.getElementById('inspectorQueue');
    var triggerPills = document.getElementById('botTriggerPills');
    var realBotBtn = document.getElementById('openRealTgBotBtn');

    if (!chatLog || !kbBox) return;

    var state = {
      trigger: 'site_hero',
      branch: 'Приветствие (точка входа)',
      tags: [],
      vars: {},
      awaiting: null,
      quest: {},
      followupSent: false
    };

    function updateRealBotLink() {
      if (!realBotBtn) return;
      var cfg = window.BUTTER_NOTE_BOT || {};
      if (cfg.telegramUsername) {
        realBotBtn.href = 'https://t.me/' + cfg.telegramUsername + '?start=' + encodeURIComponent(state.trigger);
        realBotBtn.textContent = 'Открыть @' + cfg.telegramUsername + ' в Telegram';
      } else {
        realBotBtn.href = cfg.fallbackChannelUrl || 'https://t.me/butterNoteSPB';
        realBotBtn.textContent = 'Открыть Telegram-канал @butterNoteSPB';
      }
    }

    function addTag(tag) {
      if (tag && state.tags.indexOf(tag) === -1) state.tags.push(tag);
      syncInspector();
    }

    function setVar(k, v) {
      state.vars[k] = v;
      syncInspector();
    }

    function setBranch(name) {
      state.branch = name;
      syncInspector();
    }

    function syncInspector() {
      if (inspTrigger) inspTrigger.textContent = '/start ' + (state.trigger || 'menu');
      if (inspBranch) inspBranch.textContent = state.branch;
      if (inspTags) {
        inspTags.innerHTML = state.tags.length
          ? state.tags.map(function (t) { return '<span class="insp-tag">' + t + '</span>'; }).join(' ')
          : '<span style="opacity:0.65;">пока нет тегов</span>';
      }
      if (inspVars) {
        var keys = Object.keys(state.vars);
        inspVars.innerHTML = keys.length
          ? keys.map(function (k) { return '<div><code>' + k + '</code>: ' + escapeHtml(state.vars[k]) + '</div>'; }).join('')
          : '<span style="opacity:0.65;">переменные появятся после выбора</span>';
      }
      if (inspQueue) {
        var hasOrder = state.tags.indexOf('#заявка_мк') !== -1 || state.tags.indexOf('#заявка_оформлена') !== -1;
        if (state.followupSent) {
          inspQueue.textContent = 'Триггер сработал: отправлено дожимающее сообщение';
        } else if (hasOrder) {
          inspQueue.textContent = 'Остановлен (у контакта уже есть тег заявки)';
        } else {
          inspQueue.textContent = 'Ожидает паузу 24 ч (если не появится тег заявки)';
        }
      }
    }

    function escapeHtml(s) {
      return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    function appendUserMsg(text) {
      var wrap = document.createElement('div');
      wrap.className = 'tg-msg tg-msg--user';
      wrap.innerHTML = '<div class="tg-bubble">' + escapeHtml(text) + '<span class="tg-time">сейчас</span></div>';
      chatLog.appendChild(wrap);
      chatLog.scrollTop = chatLog.scrollHeight;
    }

    function appendBotMsg(opts, buttons) {
      if (typingEl) typingEl.hidden = false;
      kbBox.innerHTML = '';
      window.setTimeout(function () {
        if (typingEl) typingEl.hidden = true;
        var wrap = document.createElement('div');
        wrap.className = 'tg-msg tg-msg--bot';
        var html = '<div class="tg-bubble">';
        if (opts.photo) {
          html += '<img src="' + opts.photo + '" alt="' + escapeHtml(opts.alt || 'Карточка бота Butter Note') + '" class="tg-photo">';
        }
        html += '<div class="tg-text">' + opts.html + '</div>';
        if (opts.downloadBtn) {
          html += '<button type="button" class="btn btn--cream btn--sm tg-doc-btn" id="tgDownloadGuideBtn">Скачать файл butter-note-aroma-guide.txt</button>';
        }
        html += '<span class="tg-time">бот</span></div>';
        wrap.innerHTML = html;
        chatLog.appendChild(wrap);

        var dl = wrap.querySelector('#tgDownloadGuideBtn');
        if (dl) dl.addEventListener('click', downloadGuideFile);

        renderButtons(buttons || []);
        chatLog.scrollTop = chatLog.scrollHeight;
      }, 240);
    }

    function renderButtons(rows) {
      kbBox.innerHTML = '';
      rows.forEach(function (row) {
        var rowEl = document.createElement('div');
        rowEl.className = 'tg-kb-row';
        row.forEach(function (btnDef) {
          if (btnDef.url) {
            var a = document.createElement('a');
            a.className = 'tg-kb-btn';
            a.href = btnDef.url;
            a.target = '_blank';
            a.rel = 'noopener noreferrer';
            a.textContent = btnDef.text + ' ↗';
            rowEl.appendChild(a);
          } else {
            var b = document.createElement('button');
            b.type = 'button';
            b.className = 'tg-kb-btn';
            b.textContent = btnDef.text;
            b.addEventListener('click', function () {
              appendUserMsg(btnDef.text);
              handleAction(btnDef.action);
            });
            rowEl.appendChild(b);
          }
        });
        kbBox.appendChild(rowEl);
      });
    }

    function mainMenuButtons() {
      return [
        [{ text: '1. Квест: собрать свой аромат', action: 'branch:quest' }],
        [{ text: '2. Забрать бесплатный гид для дома', action: 'branch:lead_magnet' }],
        [{ text: '3. Сет-знакомство «Первая нота» (' + pNum('tripwire', 490) + ')', action: 'branch:tripwire' }],
        [{ text: '4. Афиша и запись на мастер-класс', action: 'branch:schedule' }],
        [{ text: '5. Подарочные сертификаты и события', action: 'branch:cert' }],
        [{ text: '6. Вопросы, аллергии и контакты СПб', action: 'branch:faq' }]
      ];
    }

    function startWithTrigger(triggerName) {
      chatLog.innerHTML = '';
      state.trigger = triggerName || 'site_hero';
      state.tags = ['#запустил_бота'];
      state.vars = { entry_trigger: state.trigger };
      state.awaiting = null;
      state.quest = {};
      state.followupSent = false;
      addTag('#триггер_' + state.trigger);
      updateRealBotLink();

      if (triggerPills) {
        triggerPills.querySelectorAll('.filter-pill').forEach(function (p) {
          p.classList.toggle('is-active', p.getAttribute('data-start-trigger') === state.trigger);
        });
      }

      appendUserMsg('/start ' + state.trigger);

      if (state.trigger === 'quest') return handleAction('branch:quest');
      if (state.trigger === 'lead_magnet') return handleAction('branch:lead_magnet');
      if (state.trigger === 'tripwire') return handleAction('branch:tripwire');
      if (state.trigger === 'cert') return handleAction('branch:cert');
      if (state.trigger === 'faq') return handleAction('branch:faq');

      setBranch('Приветствие (главное меню)');
      appendBotMsg({
        photo: 'images/bot-welcome-butter-note.jpg',
        alt: 'Приветственная карточка Telegram-бота Арома-сомелье Butter Note',
        html: 'Привет! Я <strong>Арома-сомелье Butter Note («Нота Масла»)</strong> в СПб.<br><br>Помогу за 1 минуту подобрать формулу твоего диффузора 100 мл, подарю гайд по комнатам или оформлю сет-знакомство за ' + pNum('tripwire', 490) + '. Выбери ветку:'
      }, mainMenuButtons());
    }

    function handleAction(action) {
      var parts = action.split(':');
      var cmd = parts[0];

      if (cmd === 'branch') {
        var sub = parts[1];
        if (sub === 'menu') {
          setBranch('Главное меню');
          state.awaiting = null;
          appendBotMsg({
            photo: 'images/bot-welcome-butter-note.jpg',
            alt: 'Меню бота Butter Note',
            html: 'Выбери нужное направление в меню ниже:'
          }, mainMenuButtons());
        } else if (sub === 'quest') {
          setBranch('Ветка 1 · Квест (Шаг 1/3)');
          addTag('#начал_квест');
          appendBotMsg({
            html: '<strong>Ветка 1 · Ароматный квест (Шаг 1 из 3)</strong><br><br>Какое настроение хочется создать вечером дома?'
          }, [
            [{ text: 'Сочное ягодное, как тарт после прогулки', action: 'q1:berry' }],
            [{ text: 'Тёплое и пряное — плед, корица и дождь', action: 'q1:spice' }],
            [{ text: 'Свежее, как букет прохладных цветов', action: 'q1:floral' }],
            [{ text: 'Мягкое, спокойное, со сливочной тишиной', action: 'q1:cream' }]
          ]);
        } else if (sub === 'lead_magnet') {
          setBranch('Ветка 2 · Лид-магнит (Гайд)');
          addTag('#получил_гайд');
          appendBotMsg({
            photo: 'images/bot-lead-magnet-guide.jpg',
            alt: 'Карточка бесплатного гайда Butter Note',
            html: '<strong>Ветка 2 · Лид-магнит: «Как подобрать аромат для каждой комнаты»</strong><br><br>Внутри — 5 готовых сочетаний масел и точная дозировка палочек для прихожей, гостиной, спальни и рабочего стола.',
            downloadBtn: true
          }, [
            [{ text: 'Пройти квест и узнать свой рецепт', action: 'branch:quest' }],
            [{ text: 'Посмотреть афишу в СПб', action: 'branch:schedule' }],
            [{ text: 'В главное меню', action: 'branch:menu' }]
          ]);
        } else if (sub === 'tripwire') {
          setBranch('Ветка 3 · Трипвайер (' + pNum('tripwire', 490) + ')');
          addTag('#интерес_трипвайер');
          appendBotMsg({
            photo: 'images/bot-tripwire-first-note.jpg',
            alt: 'Сет-знакомство Первая нота — трипвайер Butter Note',
            html: '<strong>Ветка 3 · Сет-знакомство «Первая нота» за ' + pNum('tripwire', 490) + '</strong><br><br>• 3 стеклянных пробника по 5 мл<br>• Печатная карта сочетания нот<br>• <strong>Вся сумма ' + pNum('tripwire_deposit', 490) + ' идёт в депозит</strong> при записи на МК в течение 30 дней!'
          }, [
            [{ text: 'Самовывоз (ул. Рубинштейна, 23)', action: 'tripwire:pickup' }],
            [{ text: 'Доставка по СПб', action: 'tripwire:delivery' }],
            [{ text: 'В главное меню', action: 'branch:menu' }]
          ]);
        } else if (sub === 'schedule') {
          setBranch('Ветка 4 · Афиша и запись');
          addTag('#смотрел_афишу');
          appendBotMsg({
            photo: 'images/process-sozdaniya-diffuzora-spb.jpg',
            alt: 'Процесс создания диффузора на мастер-классе Butter Note',
            html: '<strong>Ветка 4 · Афиша и запись на мастер-класс (СПб)</strong><br><br>Включено: 35+ нот, большой флакон 100 мл, палочки и бирка с рецептом. Выбери формат:'
          }, [
            [{ text: 'Групповой МК (100 мл) — ' + pNum('group_mk', 3900), action: 'mk_fmt:group' }],
            [{ text: 'Парный вечер для двоих — ' + pNum('pair_mk', 6800), action: 'mk_fmt:pair' }],
            [{ text: 'Онлайн-МК с набором — ' + pNum('online_mk', 3500), action: 'mk_fmt:online' }],
            [{ text: 'Абонемент на 3 встречи — ' + pNum('abonement_3', 9900), action: 'mk_fmt:abonement' }],
            [{ text: 'В главное меню', action: 'branch:menu' }]
          ]);
        } else if (sub === 'cert') {
          setBranch('Ветка 5 · Подарки и B2B');
          addTag('#интерес_подарок_b2b');
          appendBotMsg({
            photo: 'images/interyer-studii-aromatov-spb.jpg',
            alt: 'Интерьер студии Butter Note для сертификатов и корпоративов',
            html: '<strong>Ветка 5 · Подарочные сертификаты и выездные события</strong><br><br>Выбираете подарок близкому человеку или организуете девичник / корпоратив в СПб и ЛО?'
          }, [
            [{ text: 'Подарочный сертификат (от ' + pNum('cert_from', 3900) + ')', action: 'cert:personal' }],
            [{ text: 'Корпоратив / девичник (от ' + pNum('corp_from', 3500) + '/чел.)', action: 'cert:corp' }],
            [{ text: 'В главное меню', action: 'branch:menu' }]
          ]);
        } else if (sub === 'faq') {
          setBranch('Ветка 6 · FAQ и контакты');
          addTag('#изучал_faq');
          appendBotMsg({
            html: '<strong>Ветка 6 · Вопросы, безопасность и контакты</strong><br><br>Нажми на волнующий вопрос или открой наши площадки:'
          }, [
            [{ text: 'У меня нет опыта — точно получится?', action: 'faq:experience' }],
            [{ text: 'А если у меня аллергия на запахи?', action: 'faq:allergy' }],
            [{ text: 'Адрес студии в СПб и перенос записи', action: 'faq:address' }],
            [{ text: 'ВКонтакте', url: 'https://vk.ru/butternote' }, { text: 'Telegram-канал', url: 'https://t.me/butterNoteSPB' }],
            [{ text: 'В главное меню', action: 'branch:menu' }]
          ]);
        }
      } else if (cmd === 'q1') {
        state.quest.q1 = parts[1];
        setVar('mood', parts[1]);
        setBranch('Ветка 1 · Квест (Шаг 2/3)');
        appendBotMsg({
          html: '<strong>Ароматный квест (Шаг 2 из 3)</strong><br><br>Куда ты поставишь свой первый диффузор 100 мл?'
        }, [
          [{ text: 'На кухню или в гостиную для гостей', action: 'q2:berry' }],
          [{ text: 'В прихожую — встречать тёплым шлейфом', action: 'q2:spice' }],
          [{ text: 'В ванную или на рабочий стол', action: 'q2:floral' }],
          [{ text: 'В спальню на прикроватную тумбу', action: 'q2:cream' }]
        ]);
      } else if (cmd === 'q2') {
        state.quest.q2 = parts[1];
        setVar('room', parts[1]);
        setBranch('Ветка 1 · Квест (Шаг 3/3)');
        appendBotMsg({
          html: '<strong>Ароматный квест (Шаг 3 из 3)</strong><br><br>Какие парфюмерные ноты ближе всего к твоему вкусу?'
        }, [
          [{ text: 'Черника, спелая малина, лист смородины', action: 'q3:berry' }],
          [{ text: 'Цейлонская корица, ваниль и лёгкий дым', action: 'q3:spice' }],
          [{ text: 'Голубая гортензия, антуриум, белый мускус', action: 'q3:floral' }],
          [{ text: 'Сливочная база, бобы тонка, светлый кедр', action: 'q3:cream' }]
        ]);
      } else if (cmd === 'q3') {
        state.quest.q3 = parts[1];
        var colKey = scoreQuest(state.quest.q1, state.quest.q2, state.quest.q3);
        var col = COLLECTIONS[colKey];
        setVar('quest_collection', colKey);
        addTag('#прошел_квест');
        addTag(col.tag);
        setBranch('Ветка 1 · Результат квеста');
        appendBotMsg({
          photo: col.photo,
          alt: col.alt,
          html: '<strong>Твой идеальный рецепт — ' + col.title + '!</strong><br><br>' + col.recipe + '<br><br>' + col.tip + '<br><br>Дарю промокод <strong>NOTE15</strong> (-' + pNum('pilot_discount_percent', 15) + ' на пилотную группу).'
        }, [
          [{ text: 'Записаться на МК (' + col.title + ')', action: 'branch:schedule' }],
          [{ text: 'Попробовать сет за ' + pNum('tripwire', 490), action: 'branch:tripwire' }],
          [{ text: 'В главное меню', action: 'branch:menu' }]
        ]);
      } else if (cmd === 'tripwire') {
        var label = parts[1] === 'pickup' ? 'Самовывоз (ул. Рубинштейна, 23)' : 'Доставка по СПб';
        setVar('tripwire_delivery', label);
        state.awaiting = 'lead_tripwire';
        appendBotMsg({
          html: 'Выбран способ: <strong>' + label + '</strong>.<br><br>Напиши в поле ввода ниже своё <strong>имя и телефон/Telegram</strong> (например: <code>Аня, +7 999 123-45-67</code>), чтобы оформить сет за ' + pNum('tripwire', 490) + '!'
        }, [[{ text: 'В главное меню', action: 'branch:menu' }]]);
      } else if (cmd === 'mk_fmt') {
        var fmtMap = {
          group: 'Групповой МК (' + pNum('group_mk', 3900) + ')',
          pair: 'Парный вечер (' + pNum('pair_mk', 6800) + ')',
          online: 'Онлайн-МК (' + pNum('online_mk', 3500) + ')',
          abonement: 'Абонемент 3 занятия (' + pNum('abonement_3', 9900) + ')'
        };
        setVar('mk_format', fmtMap[parts[1]] || 'Групповой МК');
        appendBotMsg({
          html: 'Формат: <strong>' + escapeHtml(state.vars.mk_format) + '</strong>.<br><br>Выбери ближайшую дату в студии (ул. Рубинштейна, 23):'
        }, [
          [{ text: 'Пт 19:00 · «Корица и дым» (3 места)', action: 'mk_date:pt19' }],
          [{ text: 'Сб 15:00 · «Ягодный вечер» (4 места)', action: 'mk_date:sb15' }],
          [{ text: 'Вс 14:00 · Базовый МК (скидка -' + pNum('pilot_discount_percent', 15) + ')', action: 'mk_date:vs14' }]
        ]);
      } else if (cmd === 'mk_date') {
        var dMap = { pt19: 'Пт 19:00 — «Корица и дым»', sb15: 'Сб 15:00 — «Ягодный вечер»', vs14: 'Вс 14:00 — Базовый МК' };
        setVar('mk_date', dMap[parts[1]] || parts[1]);
        state.awaiting = 'lead_mk';
        appendBotMsg({
          html: 'Дата: <strong>' + escapeHtml(state.vars.mk_date) + '</strong>.<br><br>Напиши в поле ввода ниже <strong>имя, телефон и есть ли аллергия на запахи</strong>:'
        }, [[{ text: 'В главное меню', action: 'branch:menu' }]]);
      } else if (cmd === 'cert') {
        var isPersonal = parts[1] === 'personal';
        setVar('cert_kind', isPersonal ? 'Подарочный сертификат' : 'Корпоратив / девичник');
        state.awaiting = isPersonal ? 'lead_cert' : 'lead_corp';
        appendBotMsg({
          html: isPersonal
            ? '<strong>«Подарок, который пахнет тобой»</strong><br><br>Электронный PDF за 5 минут или печатный конверт, срок 6 месяцев.<br>Напиши в поле ниже имя получателя и свой контакт:'
            : '<strong>Корпоративные и выездные мастер-классы в СПб и ЛО</strong><br><br>От ' + pNum('corp_from', 3500) + '/чел. (от 10 гостей), оплата по счёту.<br>Укажите количество гостей, дату и контакт в поле ниже:'
        }, [[{ text: 'В главное меню', action: 'branch:menu' }]]);
      } else if (cmd === 'faq') {
        var ans = {
          experience: '<strong>Опыт не нужен!</strong> Ведущий-ароматист рядом на каждом шаге: сначала слушаешь мононоты на блоттерах, пробуешь пропорции и только потом заливаешь формулу во флакон 100 мл.',
          allergy: '<strong>Безопасность по стандартам IFRA:</strong> при записи уточняем аллергии, работаем в проветриваемой малой группе (2–8 гостей) или предлагаем начать дома с сета за ' + pNum('tripwire', 490) + '.',
          address: '<strong>Контакты Butter Note:</strong><br>• Санкт-Петербург, ул. Рубинштейна, 23, 2 этаж (м. Достоевская)<br>• Ежедневно 11:00–21:00 · +7 (812) 409-28-14<br>• Бесплатный перенос записи за 48 часов.'
        };
        appendBotMsg({ html: ans[parts[1]] || ans.address }, [
          [{ text: 'Записаться на МК', action: 'branch:schedule' }],
          [{ text: 'Другие вопросы', action: 'branch:faq' }]
        ]);
      }
    }

    if (inputForm && inputField) {
      inputForm.addEventListener('submit', function (e) {
        e.preventDefault();
        var val = (inputField.value || '').trim();
        if (!val) return;
        inputField.value = '';
        appendUserMsg(val);

        if (state.awaiting) {
          var kind = state.awaiting;
          state.awaiting = null;
          setVar('contact', val);
          addTag(kind === 'lead_mk' ? '#заявка_мк' : '#заявка_оформлена');
          appendBotMsg({
            html: '<strong>Спасибо! Заявка зафиксирована.</strong><br><br>Мы передали данные администратору и присвоили тег <code>' + (kind === 'lead_mk' ? '#заявка_мк' : '#заявка_оформлена') + '</code> — теперь триггер дожима автоматически остановлен.'
          }, [[{ text: 'Вернуться в главное меню', action: 'branch:menu' }]]);
        } else {
          appendBotMsg({
            html: 'Чтобы быстро подобрать аромат или оформить заявку, выбери нужный шаг кнопкой меню:'
          }, mainMenuButtons());
        }
      });
    }

    if (triggerPills) {
      triggerPills.addEventListener('click', function (e) {
        var btn = e.target.closest('[data-start-trigger]');
        if (!btn) return;
        startWithTrigger(btn.getAttribute('data-start-trigger'));
      });
    }

    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        startWithTrigger('site_hero');
      });
    }

    if (simTriggerBtn) {
      simTriggerBtn.addEventListener('click', function () {
        var hasOrder = state.tags.indexOf('#заявка_мк') !== -1 || state.tags.indexOf('#заявка_оформлена') !== -1;
        if (hasOrder) {
          appendBotMsg({
            html: '<em>[Логика Unisender]</em> У тебя уже есть тег заявки — отложенный триггер через 24 часа <strong>не беспокоит повторно</strong> и сценарий завершается.'
          }, mainMenuButtons());
          return;
        }
        state.followupSent = true;
        addTag('#отправлен_триггер_24ч');
        setBranch('Триггер через 24 часа (дожим)');
        var colKey = state.vars.quest_collection;
        var colName = colKey && COLLECTIONS[colKey] ? COLLECTIONS[colKey].title : '«Первая нота»';
        appendBotMsg({
          html: '<strong>⏱ Отложенный триггер через 24 часа (условие: нет заявки)</strong><br><br>Помнишь твой аромат ' + colName + '? Начни знакомство без риска с сета <strong>«Первая нота» за ' + pNum('tripwire', 490) + '</strong> (3 пробника + депозит ' + pNum('tripwire_deposit', 490) + ' на МК) или примени промокод <strong>NOTE15</strong>!'
        }, [
          [{ text: 'Заказать сет за ' + pNum('tripwire', 490), action: 'branch:tripwire' }],
          [{ text: 'Записаться на МК (-' + pNum('pilot_discount_percent', 15) + ')', action: 'branch:schedule' }]
        ]);
      });
    }

    var params = new URLSearchParams(window.location.search);
    var urlStart = params.get('start') || 'site_hero';
    startWithTrigger(urlStart);
  }

  document.addEventListener('DOMContentLoaded', initBotSimulator);
})();
