import { createContext, useContext } from 'react';

export const AppCtx = createContext(null);
/** { conn, demo, options, toast(msg, tone), notify(error), recheck() } */
export const useApp = () => useContext(AppCtx);
