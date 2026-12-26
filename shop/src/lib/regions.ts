import type { I18nText, Locale } from "@/i18n/config";

/** Districts and municipalities of Moldova. The keys are the ones stored on shipping zones and orders. */
export const regions: Record<string, Required<I18nText>> = {
  chisinau: { ro: "Chișinău", ru: "Кишинёв", en: "Chișinău" },
  balti: { ro: "Bălți", ru: "Бельцы", en: "Bălți" },
  "anenii-noi": { ro: "Anenii Noi", ru: "Новые Анены", en: "Anenii Noi" },
  basarabeasca: { ro: "Basarabeasca", ru: "Бессарабка", en: "Basarabeasca" },
  briceni: { ro: "Briceni", ru: "Бричаны", en: "Briceni" },
  cahul: { ro: "Cahul", ru: "Кагул", en: "Cahul" },
  calarasi: { ro: "Călărași", ru: "Калараш", en: "Călărași" },
  cantemir: { ro: "Cantemir", ru: "Кантемир", en: "Cantemir" },
  causeni: { ro: "Căușeni", ru: "Каушаны", en: "Căușeni" },
  cimislia: { ro: "Cimișlia", ru: "Чимишлия", en: "Cimișlia" },
  criuleni: { ro: "Criuleni", ru: "Криуляны", en: "Criuleni" },
  donduseni: { ro: "Dondușeni", ru: "Дондюшаны", en: "Dondușeni" },
  drochia: { ro: "Drochia", ru: "Дрокия", en: "Drochia" },
  dubasari: { ro: "Dubăsari", ru: "Дубоссары", en: "Dubăsari" },
  edinet: { ro: "Edineț", ru: "Единцы", en: "Edineț" },
  falesti: { ro: "Fălești", ru: "Фалешты", en: "Fălești" },
  floresti: { ro: "Florești", ru: "Флорешты", en: "Florești" },
  gagauzia: { ro: "UTA Găgăuzia", ru: "Гагаузия", en: "Gagauzia" },
  glodeni: { ro: "Glodeni", ru: "Глодяны", en: "Glodeni" },
  hincesti: { ro: "Hîncești", ru: "Хынчешты", en: "Hîncești" },
  ialoveni: { ro: "Ialoveni", ru: "Яловены", en: "Ialoveni" },
  leova: { ro: "Leova", ru: "Леова", en: "Leova" },
  nisporeni: { ro: "Nisporeni", ru: "Ниспорены", en: "Nisporeni" },
  ocnita: { ro: "Ocnița", ru: "Окница", en: "Ocnița" },
  orhei: { ro: "Orhei", ru: "Оргеев", en: "Orhei" },
  rezina: { ro: "Rezina", ru: "Резина", en: "Rezina" },
  riscani: { ro: "Rîșcani", ru: "Рышканы", en: "Rîșcani" },
  singerei: { ro: "Sîngerei", ru: "Сынжерей", en: "Sîngerei" },
  soroca: { ro: "Soroca", ru: "Сороки", en: "Soroca" },
  straseni: { ro: "Strășeni", ru: "Страшены", en: "Strășeni" },
  soldanesti: { ro: "Șoldănești", ru: "Шолданешты", en: "Șoldănești" },
  "stefan-voda": { ro: "Ștefan Vodă", ru: "Штефан-Водэ", en: "Ștefan Vodă" },
  taraclia: { ro: "Taraclia", ru: "Тараклия", en: "Taraclia" },
  telenesti: { ro: "Telenești", ru: "Теленешты", en: "Telenești" },
  transnistria: { ro: "Stânga Nistrului", ru: "Левобережье Днестра", en: "Left bank of the Dniester" },
  ungheni: { ro: "Ungheni", ru: "Унгены", en: "Ungheni" },
};

export const isRegion = (key: string): boolean => Object.hasOwn(regions, key);
export const regionName = (key: string | null, locale: Locale): string => (key && isRegion(key) ? regions[key][locale] : (key ?? ""));

/** Chișinău and Bălți first, then the districts in alphabetical order for the language. */
export function regionOptions(locale: Locale): { value: string; label: string }[] {
  const all = Object.entries(regions).map(([value, name]) => ({ value, label: name[locale] }));
  const collator = new Intl.Collator(locale);
  return [...all.slice(0, 2), ...all.slice(2).sort((a, b) => collator.compare(a.label, b.label))];
}
