const central = 'https://pedrokam700.github.io/Central-de-Controle-/';
const home = 'http://172.29.185.215/asymes/home';
chrome.runtime.onMessage.addListener((query, sender, respond) => {
  if (sender.frameId !== 0 || !sender.url?.startsWith(central) || query?.type !== 'summary3028') return;
  async function read() {
    const tabs = await chrome.tabs.query({url:home + '*',windowId:sender.tab.windowId});
    const eligible = tabs.filter(tab => new URL(tab.url).pathname === '/asymes/home');
    const tab = eligible.sort((a,b) => (b.lastAccessed || 0) - (a.lastAccessed || 0))[0];
    if (!tab) throw Error('Abra o A-MES e entre na mesma janela do navegador.');
    try {
      return await chrome.tabs.sendMessage(tab.id, query, {frameId:0});
    } catch {
      throw Error('Atualize a aba do A-MES para ativar a conexão deste posto.');
    }
  }
  read().then(respond, e => respond({error:e.message}));
  return true;
});
