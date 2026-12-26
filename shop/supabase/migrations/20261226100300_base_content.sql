-- What every installation needs: categories, delivery zones, settings and page texts.
-- Everything here can be changed in the admin panel.

create function pg_temp.t(ro text, ru text, en text) returns jsonb language sql as
$$ select jsonb_build_object('ro', ro, 'ru', ru, 'en', en) $$;

insert into public.categories (slug, kind, name, description, image_url, sort) values
  ('electric-scooters', 'scooter', pg_temp.t('Trotinete electrice', 'Электросамокаты', 'Electric scooters'),
   pg_temp.t('De la modele ușoare pentru oraș la trotinete cu două motoare.', 'От лёгких городских моделей до самокатов с двумя моторами.', 'From light city models to dual-motor machines.'), '/categories/scooter.webp', 1),
  ('electric-bikes', 'ebike', pg_temp.t('Biciclete electrice', 'Электровелосипеды', 'Electric bikes'),
   pg_temp.t('Biciclete pliabile, de munte și cu anvelope late.', 'Складные, горные и с широкими шинами.', 'Folding, mountain and fat-tyre bikes.'), '/categories/ebike.webp', 2),
  ('electric-dirt-bikes', 'dirtbike', pg_temp.t('Motociclete electrice off-road', 'Электромотоциклы для бездорожья', 'Electric dirt bikes'),
   pg_temp.t('Construite pentru teren, nu pentru asfalt.', 'Созданы для бездорожья, а не для асфальта.', 'Built for dirt, not for tarmac.'), '/categories/dirtbike.webp', 3),
  ('accessories', 'accessory', pg_temp.t('Accesorii', 'Аксессуары', 'Accessories'),
   pg_temp.t('Căști, lacăte, mănuși și suporturi.', 'Шлемы, замки, перчатки и держатели.', 'Helmets, locks, gloves and mounts.'), '/categories/accessory.webp', 4),
  ('spare-parts', 'part', pg_temp.t('Piese de schimb', 'Запчасти', 'Spare parts'),
   pg_temp.t('Anvelope, plăcuțe de frână, încărcătoare.', 'Шины, тормозные колодки, зарядные устройства.', 'Tyres, brake pads, chargers.'), '/categories/part.webp', 5);

insert into public.brands (slug, name, sort) values
  ('kukirin', 'KuKirin', 1), ('joyor', 'Joyor', 2), ('ootd', 'OOTD', 3), ('talaria', 'Talaria', 4),
  ('surron', 'Sur-Ron', 5), ('engwe', 'ENGWE', 6);

-- Starting rates. The owner replaces them with the courier's real price list (Admin → Delivery).
insert into public.shipping_zones (name, regions, base_price, included_kg, price_per_extra_kg, free_over, eta_min_days, eta_max_days, sort, is_active, cod_allowed) values
  (pg_temp.t('Chișinău', 'Кишинёв', 'Chișinău'), array['chisinau'], 60, 5, 3, 10000, 1, 2, 1, true, true),
  (pg_temp.t('Centru', 'Центр', 'Central Moldova'), array['anenii-noi', 'calarasi', 'criuleni', 'dubasari', 'hincesti', 'ialoveni', 'nisporeni',
    'orhei', 'rezina', 'straseni', 'soldanesti', 'telenesti', 'ungheni'], 90, 5, 5, 15000, 1, 3, 2, true, true),
  (pg_temp.t('Nord', 'Север', 'Northern Moldova'), array['balti', 'briceni', 'donduseni', 'drochia', 'edinet', 'falesti', 'floresti', 'glodeni',
    'ocnita', 'riscani', 'singerei', 'soroca'], 100, 5, 6, 15000, 2, 4, 3, true, true),
  (pg_temp.t('Sud și Găgăuzia', 'Юг и Гагаузия', 'Southern Moldova and Gagauzia'), array['basarabeasca', 'cahul', 'cantemir', 'causeni', 'cimislia',
    'gagauzia', 'leova', 'stefan-voda', 'taraclia'], 100, 5, 6, 15000, 2, 4, 4, true, true),
  (pg_temp.t('Stânga Nistrului', 'Левобережье Днестра', 'Left bank of the Dniester'), array['transnistria'], 150, 5, 8, null, 3, 7, 5, false, false);

insert into public.store_settings (key, value, is_public) values
  ('store', '{"name": "Curent", "legal_name": "", "idno": "", "email": "", "phone": "", "address": "", "pickup_address": "", "hours": {"ro": "", "ru": "", "en": ""}, "map_url": "", "facebook": "", "instagram": "", "telegram": ""}', true),
  ('commerce', '{"eur_rate": 19.90, "eur_rate_date": "2026-12-26", "demo_mode": false, "demo_checkout": false, "cod_enabled": true, "cod_max_mdl": null, "pickup_enabled": true, "bank_transfer_enabled": false, "maib_enabled": false}', true),
  ('bank', '{"beneficiary": "", "iban": "", "bank": "", "bic": ""}', false),
  ('home', jsonb_build_object(
    'title', pg_temp.t('Putere electrică, pe două roți', 'Электрическая тяга на двух колёсах', 'Electric power on two wheels'),
    'subtitle', pg_temp.t('Trotinete, biciclete și motociclete electrice, cu livrare în toată Moldova sau ridicare din Chișinău.',
      'Электросамокаты, велосипеды и мотоциклы с доставкой по всей Молдове или самовывозом в Кишинёве.',
      'Electric scooters, bikes and dirt bikes, delivered anywhere in Moldova or ready for pickup in Chișinău.'),
    'image_url', '/hero/hero.webp', 'cta_href', '/shop'), true),
  ('promo', jsonb_build_object('is_active', false, 'title', pg_temp.t('Ofertă', 'Акция', 'Offer'), 'text', pg_temp.t('-', '-', '-'), 'code', '', 'href', '/shop'), true),
  ('announcement', jsonb_build_object('is_active', false, 'text', pg_temp.t('-', '-', '-')), true);

insert into public.content_pages (slug, title, body) values
('about', pg_temp.t('Despre noi', 'О нас', 'About us'), pg_temp.t(
$x$Vindem un singur lucru: mobilitate electrică pe două roți. Trotinete pentru drumul zilnic, biciclete pentru distanțe mai lungi, motociclete off-road pentru teren, plus piesele și accesoriile care le țin în mers.

## Cum alegem produsele

Alegem mărci pentru care putem aduce piese de schimb. Un vehicul fără plăcuțe de frână, anvelope sau încărcător de rezervă nu este o cumpărare bună, oricât ar costa.

## Cum prezentăm specificațiile

Cifrele de pe pagina produsului sunt cele publicate de producător. Dacă producătorul nu publică o valoare, scriem asta în loc să o ghicim. Autonomia reală este de obicei mai mică decât cea declarată: depinde de greutate, temperatură, teren și viteză.

## Recenzii

Doar clienții care au primit un produs îl pot evalua. Nu cumpărăm recenzii și nu le ștergem pe cele critice.$x$,
$x$Мы продаём одно: электрический транспорт на двух колёсах. Самокаты для ежедневных поездок, велосипеды для больших расстояний, мотоциклы для бездорожья, а также запчасти и аксессуары, чтобы всё это ездило.

## Как мы выбираем товары

Мы берём марки, для которых можем привезти запчасти. Техника без колодок, шин и запасной зарядки — плохая покупка при любой цене.

## Как мы показываем характеристики

Цифры на странице товара опубликованы производителем. Если производитель не публикует значение, мы так и пишем и не гадаем. Реальный запас хода обычно меньше заявленного: он зависит от веса, температуры, рельефа и скорости.

## Отзывы

Оценить товар может только клиент, который его получил. Мы не покупаем отзывы и не удаляем критические.$x$,
$x$We sell one thing: electric mobility on two wheels. Scooters for the daily commute, bikes for longer distances, dirt bikes for rough ground, and the parts and accessories that keep them running.

## How we choose products

We pick brands we can get spare parts for. A vehicle without brake pads, tyres or a spare charger is a bad purchase at any price.

## How we show specifications

The figures on a product page are the ones the manufacturer publishes. When a manufacturer does not publish a value we say so and do not guess. Real range is usually lower than the claimed one: it depends on weight, temperature, terrain and speed.

## Reviews

Only customers who received a product can rate it. We do not buy reviews and we do not delete critical ones.$x$)),

('shipping', pg_temp.t('Livrare', 'Доставка', 'Shipping'), pg_temp.t(
$x$Livrăm prin curier în Chișinău și în toate raioanele. Prețul depinde de zonă și de greutate; îl vedeți în calculatorul de mai sus și în coș, înainte de a comanda.

## Ridicare din Chișinău

Ridicarea este gratuită. Vă scriem sau vă sunăm când comanda este pregătită. Luați cu dumneavoastră un act de identitate și numărul comenzii.

## La primire

Verificați coletul în prezența curierului. Dacă ambalajul este deteriorat, notați asta în documentul de livrare și contactați-ne în aceeași zi.

## Baterii

Vehiculele cu baterii litiu se transportă ca mărfuri speciale, de aceea livrarea lor poate dura mai mult decât cea a accesoriilor.$x$,
$x$Мы доставляем курьером в Кишинёв и во все районы. Цена зависит от зоны и веса; вы видите её в калькуляторе выше и в корзине до оформления заказа.

## Самовывоз в Кишинёве

Самовывоз бесплатный. Мы напишем или позвоним, когда заказ будет готов. Возьмите с собой документ и номер заказа.

## При получении

Проверьте посылку в присутствии курьера. Если упаковка повреждена, отметьте это в накладной и свяжитесь с нами в тот же день.

## Аккумуляторы

Техника с литиевыми аккумуляторами перевозится как особый груз, поэтому её доставка может занять больше времени, чем доставка аксессуаров.$x$,
$x$We deliver by courier to Chișinău and every district. The price depends on the zone and the weight; you see it in the calculator above and in the cart before you order.

## Pickup in Chișinău

Pickup is free. We write or call when the order is ready. Bring an ID and the order number.

## When it arrives

Check the parcel while the courier is there. If the packaging is damaged, note it on the delivery document and contact us the same day.

## Batteries

Vehicles with lithium batteries travel as special goods, so they can take longer to deliver than accessories.$x$)),

('returns', pg_temp.t('Retur', 'Возврат', 'Returns'), pg_temp.t(
$x$Dacă ați cumpărat online, vă puteți răzgândi în 14 zile de la primirea produsului, fără să explicați motivul.

## Cum returnați

- Scrieți-ne prin pagina de contact numărul comenzii și produsul pe care îl returnați.
- Trimiteți sau aduceți produsul complet, cu încărcător, chei și documente.
- Banii se întorc în cel mult 14 zile de la primirea cererii, prin aceeași metodă de plată.

## Ce trebuie să știți

Puteți verifica produsul așa cum ați face-o într-un magazin. Dacă vehiculul a fost folosit mai mult decât este necesar pentru verificare, suma returnată poate fi redusă cu valoarea pierdută.

## Produs greșit sau defect

Dacă produsul primit este greșit sau defect, transportul de retur îl plătim noi.$x$,
$x$Если вы купили онлайн, вы можете передумать в течение 14 дней после получения товара без объяснения причин.

## Как вернуть

- Напишите нам через страницу контактов номер заказа и товар, который возвращаете.
- Отправьте или привезите товар полностью: с зарядкой, ключами и документами.
- Деньги возвращаются не позднее 14 дней после получения заявления, тем же способом оплаты.

## Что нужно знать

Вы можете проверить товар так же, как в магазине. Если техникой пользовались больше, чем нужно для проверки, сумма возврата может быть уменьшена на потерянную стоимость.

## Не тот товар или брак

Если пришёл не тот или неисправный товар, обратную доставку оплачиваем мы.$x$,
$x$If you bought online, you can change your mind within 14 days of receiving the product, without giving a reason.

## How to return

- Send us the order number and the product you are returning through the contact page.
- Send or bring back the complete product with charger, keys and documents.
- The money is returned within 14 days of receiving your request, by the same payment method.

## What to know

You can inspect the product the way you would in a shop. If a vehicle was used more than that, the refund can be reduced by the value lost.

## Wrong or faulty product

If you received the wrong product or a faulty one, we pay for the return transport.$x$)),

('warranty', pg_temp.t('Garanție', 'Гарантия', 'Warranty'), pg_temp.t(
$x$Fiecare produs are garanția legală prevăzută de legislația Republicii Moldova. Dacă producătorul oferă un termen propriu, îl găsiți pe pagina produsului.

## Ce acoperă garanția

- Defecte de fabricație ale cadrului, motorului, controlerului și bateriei.
- Defecte electrice care nu sunt cauzate de apă sau de modificări.

## Ce nu acoperă

- Uzura normală: anvelope, camere, plăcuțe de frână, manșoane.
- Daune provocate de căderi, supraîncărcare, apă peste gradul de protecție declarat sau modificări ale controlerului.
- Pierderea treptată a capacității bateriei în limitele indicate de producător.

## Cum folosiți garanția

Scrieți-ne numărul comenzii, o descriere a problemei și o fotografie sau un video. Vă răspundem cu pașii următori: reparație, înlocuire sau rambursare.$x$,
$x$На каждый товар действует законная гарантия, предусмотренная законодательством Республики Молдова. Если производитель даёт собственный срок, он указан на странице товара.

## Что покрывает гарантия

- Заводские дефекты рамы, мотора, контроллера и аккумулятора.
- Электрические неисправности, не вызванные водой или переделками.

## Что не покрывает

- Обычный износ: шины, камеры, тормозные колодки, грипсы.
- Повреждения от падений, перегрузки, воды сверх заявленной защиты или изменений контроллера.
- Постепенную потерю ёмкости аккумулятора в пределах, указанных производителем.

## Как воспользоваться гарантией

Напишите нам номер заказа, описание проблемы и приложите фото или видео. Мы ответим, что делать дальше: ремонт, замена или возврат денег.$x$,
$x$Every product has the legal guarantee set by the law of the Republic of Moldova. If the manufacturer offers its own term, it is shown on the product page.

## What the warranty covers

- Manufacturing faults in the frame, motor, controller and battery.
- Electrical faults not caused by water or modifications.

## What it does not cover

- Normal wear: tyres, tubes, brake pads, grips.
- Damage from falls, overloading, water beyond the stated rating, or controller changes.
- Gradual loss of battery capacity within the limits given by the manufacturer.

## How to use it

Send us the order number, a description of the problem and a photo or video. We answer with the next step: repair, replacement or refund.$x$)),

('terms', pg_temp.t('Termeni și condiții', 'Условия продажи', 'Terms of sale'), pg_temp.t(
$x$## Comanda

O comandă trimisă prin site este o ofertă de cumpărare. Contractul se încheie când confirmăm comanda. Dacă un produs nu mai este disponibil sau prețul a fost afișat greșit dintr-o eroare evidentă, vă anunțăm și nu datorați nimic.

## Prețuri și plată

Prețurile sunt în lei moldovenești (MDL). Suma în euro este orientativă, calculată la cursul afișat în ziua comenzii. Metodele de plată disponibile apar la finalizarea comenzii.

## Livrare și risc

Riscul trece la cumpărător la primirea produsului. Termenele și prețurile de livrare sunt pe pagina Livrare.

## Folosirea vehiculelor

Motocicletele off-road nu sunt destinate drumurilor publice dacă nu sunt înmatriculate. Cumpărătorul răspunde de respectarea regulilor de circulație, inclusiv a limitelor de viteză, vârstă și echipament de protecție.

## Reclamații

Scrieți-ne prin pagina de contact. Dacă nu ajungem la o soluție, vă puteți adresa autorității pentru protecția consumatorilor.$x$,
$x$## Заказ

Заказ на сайте — это предложение о покупке. Договор заключается, когда мы подтверждаем заказ. Если товара больше нет или цена показана с очевидной ошибкой, мы сообщим вам, и вы ничего не должны.

## Цены и оплата

Цены указаны в молдавских леях (MDL). Сумма в евро ориентировочная и рассчитана по курсу, показанному в день заказа. Доступные способы оплаты видны при оформлении.

## Доставка и риск

Риск переходит к покупателю при получении товара. Сроки и цены указаны на странице «Доставка».

## Использование техники

Мотоциклы для бездорожья не предназначены для дорог общего пользования, если они не зарегистрированы. Покупатель отвечает за соблюдение правил движения, включая ограничения скорости, возраста и требования к защите.

## Жалобы

Напишите нам через страницу контактов. Если мы не придём к решению, вы можете обратиться в орган по защите потребителей.$x$,
$x$## Ordering

An order sent through the site is an offer to buy. The contract is made when we confirm the order. If a product is no longer available or a price was shown with an obvious error, we tell you and you owe nothing.

## Prices and payment

Prices are in Moldovan lei (MDL). The euro amount is indicative and uses the rate shown on the day of the order. The payment methods available are shown at checkout.

## Delivery and risk

Risk passes to the buyer on receipt. Delivery times and prices are on the Shipping page.

## Using the vehicles

Off-road motorcycles are not meant for public roads unless registered. The buyer is responsible for following traffic rules, including limits on speed and age and protective equipment.

## Complaints

Write to us through the contact page. If we cannot find a solution, you can turn to the consumer protection authority.$x$)),

('privacy', pg_temp.t('Confidențialitate', 'Конфиденциальность', 'Privacy'), pg_temp.t(
$x$## Ce date păstrăm

- Pentru comenzi: nume, telefon, e-mail, adresă de livrare și produsele cumpărate.
- Pentru cont: numele, e-mailul și lista de favorite.
- Pentru mesaje: ce ne scrieți prin formularul de contact.

Nu vedem și nu păstrăm datele cardului: ele se introduc pe pagina băncii.

## De ce

Folosim datele pentru a livra comanda, pentru garanție și pentru obligațiile contabile. Nu le vindem și nu folosim urmărire publicitară.

## Ce rămâne în browser

Coșul, comparația, limba și moneda se păstrează în browserul dumneavoastră. Dacă vă autentificați, se adaugă cookie-ul de sesiune.

## Drepturile dumneavoastră

Puteți cere o copie a datelor, corectarea sau ștergerea lor prin pagina de contact. Datele din documentele contabile se păstrează cât cere legea.$x$,
$x$## Какие данные мы храним

- Для заказов: имя, телефон, e-mail, адрес доставки и купленные товары.
- Для аккаунта: имя, e-mail и избранное.
- Для сообщений: то, что вы пишете в форме контактов.

Мы не видим и не храним данные карты: они вводятся на странице банка.

## Зачем

Данные нужны для доставки заказа, гарантии и бухгалтерского учёта. Мы их не продаём и не используем рекламное отслеживание.

## Что остаётся в браузере

Корзина, сравнение, язык и валюта хранятся в вашем браузере. Если вы входите в аккаунт, добавляется cookie сессии.

## Ваши права

Через страницу контактов можно запросить копию данных, их исправление или удаление. Данные из бухгалтерских документов хранятся столько, сколько требует закон.$x$,
$x$## What we keep

- For orders: name, phone, e-mail, delivery address and the products bought.
- For an account: your name, e-mail and wishlist.
- For messages: what you write in the contact form.

We never see or keep card details: you type them on the bank's page.

## Why

We use the data to deliver the order, for the warranty and for accounting duties. We do not sell it and we do not use advertising trackers.

## What stays in the browser

The cart, comparison, language and currency are stored in your browser. If you sign in, a session cookie is added.

## Your rights

You can ask for a copy, a correction or deletion of your data through the contact page. Data in accounting documents is kept as long as the law requires.$x$));

insert into public.faq_items (question, answer, sort) values
(pg_temp.t('Cum plătesc?', 'Как оплатить?', 'How do I pay?'),
 pg_temp.t('Metodele disponibile pentru comanda dumneavoastră apar la finalizare: numerar la livrare, plată la ridicare și, când sunt activate, transfer bancar sau card online.',
 'Доступные способы видны при оформлении: наличные при доставке, оплата при самовывозе и, когда они включены, банковский перевод или карта онлайн.',
 'The methods available for your order are shown at checkout: cash on delivery, payment at pickup and, when enabled, bank transfer or card online.'), 1),
(pg_temp.t('Pot comanda fără cont?', 'Можно заказать без аккаунта?', 'Can I order without an account?'),
 pg_temp.t('Da. Primiți un număr de comandă și un link prin care urmăriți starea. Dacă vă faceți cont mai târziu cu același e-mail confirmat, comanda apare acolo.',
 'Да. Вы получите номер заказа и ссылку для отслеживания. Если позже создадите аккаунт с тем же подтверждённым e-mail, заказ появится в нём.',
 'Yes. You get an order number and a link to follow its status. If you create an account later with the same confirmed e-mail, the order appears there.'), 2),
(pg_temp.t('Autonomia afișată este reală?', 'Указанный запас хода реальный?', 'Is the range shown realistic?'),
 pg_temp.t('Este cifra producătorului, măsurată de obicei la viteză mică, cu un conducător ușor. Frigul, urcările, viteza și greutatea o reduc considerabil. Asistentul de pe site calculează cu 60% din valoarea declarată.',
 'Это цифра производителя, обычно измеренная на малой скорости с лёгким водителем. Холод, подъёмы, скорость и вес заметно её уменьшают. Помощник на сайте считает с 60% от заявленного значения.',
 'It is the manufacturer''s figure, usually measured at low speed with a light rider. Cold, hills, speed and weight reduce it considerably. The assistant on this site plans with 60% of the claimed value.'), 3),
(pg_temp.t('Pot merge pe drumurile publice?', 'Можно ездить по дорогам общего пользования?', 'Can I ride on public roads?'),
 pg_temp.t('Depinde de putere, viteză și vârstă. Verificați Regulamentul circulației rutiere în vigoare. Motocicletele off-road sunt pentru teren privat și trasee, dacă nu sunt înmatriculate.',
 'Зависит от мощности, скорости и возраста. Проверьте действующие Правила дорожного движения. Мотоциклы для бездорожья предназначены для частной территории и трасс, если они не зарегистрированы.',
 'It depends on power, speed and age. Check the road traffic rules in force. Off-road motorcycles are for private land and tracks unless registered.'), 4),
(pg_temp.t('Cum aflu ce piese se potrivesc?', 'Как узнать, какие запчасти подходят?', 'How do I know which parts fit?'),
 pg_temp.t('Pagina fiecărui vehicul arată accesoriile și piesele marcate de noi ca fiind compatibile. Dacă nu sunteți sigur, întrebați-ne înainte de a comanda.',
 'На странице каждой модели показаны аксессуары и запчасти, которые мы отметили как совместимые. Если не уверены, спросите нас до заказа.',
 'Each vehicle page lists the accessories and parts we have marked as compatible. If you are not sure, ask us before ordering.'), 5),
(pg_temp.t('Cum păstrez bateria în bună stare?', 'Как продлить жизнь аккумулятору?', 'How do I keep the battery healthy?'),
 pg_temp.t('Încărcați-o la temperatura camerei, nu o lăsați descărcată complet și, pentru depozitare lungă, păstrați-o la aproximativ jumătate din capacitate. Folosiți doar încărcătorul potrivit.',
 'Заряжайте при комнатной температуре, не оставляйте полностью разряженным, а при долгом хранении держите примерно половину заряда. Используйте только подходящую зарядку.',
 'Charge it at room temperature, do not leave it empty, and store it at about half charge for long periods. Use only the right charger.'), 6);
