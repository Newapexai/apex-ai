/** Applies the saved currency before the first paint, so prices do not flash. */
export const currencyScript = `try{if(localStorage.getItem("shop.currency")==="EUR")document.documentElement.dataset.currency="EUR"}catch(e){}`;
