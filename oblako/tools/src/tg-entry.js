import { TelegramClient, Api, utils } from "telegram";
import { StringSession } from "telegram/sessions";
import bigInt from "big-integer";
window.GramJS = { TelegramClient, Api, StringSession, utils, bigInt };
