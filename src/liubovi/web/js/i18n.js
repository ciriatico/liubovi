// The name lives here and in index.html.
export const APP = "Liubovi";

const PT = {
  chats: "Conversas", dictionary: "Dicionário", review: "Para rever", tasks: "Exercícios", people: "Pessoas", settings: "Ajustes",
  tagline: "Pratique línguas conversando com uma turma de agentes, com um dicionário sempre à mão.",
  yourName: "Como podem te chamar?", baseLanguage: "Língua do app", learning: "O que você está aprendendo?",
  levelHint: "Escolha também o seu nível em cada língua.", start: "Começar", starting: "Preparando…",
  pickLanguage: "Escolha pelo menos uma língua.",
  noChat: "Escolha uma conversa.", noMessages: "Nenhuma mensagem ainda. Diga oi!", you: "Você",
  newGroup: "Novo grupo", groupName: "Nome do grupo", groupMembers: "Quem participa? (mesma língua)", create: "Criar",
  cancel: "Cancelar", save: "Salvar", remove: "Remover", close: "Fechar", back: "Voltar",
  writeIn: "Escreva em {0}", replyTo: "Responda a {0}", send: "Enviar", record: "Falar", stop: "Parar e enviar", transcribing: "Transcrevendo…",
  noRecording: "A gravação precisa de um serviço de transcrição. Veja .env.example.", micDenied: "O navegador não liberou o microfone.",
  listen: "Ouvir", noVoice: "Seu navegador não tem uma voz em {0}.", replyFailed: "{0} não conseguiu responder.", retry: "Tentar de novo",
  typing: "{0} está escrevendo", removeGroup: "Apagar grupo", removeGroupSure: "Apagar este grupo e as mensagens dele?",
  banter: "Conversam entre si", banterNone: "não, só respondem a você", banterSome: "um pouco ({0} mensagens)", banterLots: "bastante ({0} mensagens)", banterMax: "muito ({0} mensagens)",
  carryOn: "Mais uma rodada", carryOnHint: "Eles continuam conversando entre si", editGroup: "Editar grupo",
  mentionHint: "use @nome para chamar alguém", teacher: "Professor", colleague: "Colega",
  search: "Buscar", searchWord: "Palavra ou expressão", searchPhrase: "Buscar “{0}”", searching: "Buscando “{0}”…", wordNotFound: "O Wikcionário não tem “{0}” em {1}.", slowHint: "Na primeira vez, traduzir as definições pode demorar um pouco.",
  recent: "Buscas recentes", synonyms: "Sinônimos", seeAlso: "Veja também", wiktionary: "Fonte: Wiktionary",
  translatedBy: "Definições traduzidas por {0}, podem ter erros.", notTranslated: "Definições em inglês: o modelo não conseguiu traduzir.", translateAgain: "Traduzir de novo",
  seeAll: "Ver tudo", reply: "Responder", dictionaryIntro: "Busque uma palavra. Verbos já vêm conjugados.",
  newTask: "Novo exercício", withTeacher: "Com quem", kind: "Tipo", topic: "Tema (opcional)", propose: "Pedir exercício", preparing: "Preparando…",
  writing: "Redação", translation: "Tradução", fill_gaps: "Completar lacunas", noTasks: "Um professor pode propor redações, traduções e lacunas.",
  noTeacher: "Você ainda não tem um professor. Crie um em Pessoas.",
  yourAnswer: "Sua resposta", submit: "Entregar", correcting: "Corrigindo…", corrected: "Texto corrigido", mistakes: "O que rever",
  noMistakes: "Nenhum erro. Muito bem!", toDo: "A fazer", score: "nota {0}",
  noPeople: "Ainda não tem ninguém aqui. Crie a primeira pessoa: você decide quem ela é, do que gosta e o que quer com você.",
  startFrom: "Começar de", fromScratch: "Do zero", goals: "Objetivos", instructions: "Como age com você",
  personalityHint: "Quem é, como fala, o que já viveu", interestsHint: "cinema, xadrez, política",
  goalsHint: "Ex.: me preparar para uma entrevista de emprego; me fazer usar mais o passado",
  instructionsHint: "Ex.: corrija todos os meus erros; use gírias; só fale de futebol; responda em textos longos",
  newAgent: "Criar pessoa", whoYouTalkTo: "Com quem você conversa", talk: "Conversar", name: "Nome", role: "Papel", language: "Língua", personality: "Personalidade",
  interests: "Interesses, separados por vírgula", initiative: "Puxa conversa depois de", never: "nunca", minutes: "{0} min", hours: "{0} h",
  voice: "Voz", provider: "Modelo de IA", appDefault: "Padrão do app", model: "Modelo", modelDefault: "vazio = {0}",
  removeAgentSure: "Remover {0}? A conversa direta e os exercícios dessa pessoa também serão apagadas.",
  initiativeOn: "Os agentes podem puxar conversa", notifications: "Notificações do navegador", enable: "Ativar", enabled: "Ativadas",
  blocked: "Bloqueadas nas permissões do navegador", defaultModel: "Modelo padrão", providers: "Conexões", ready: "Funcionando",
  audio: "Áudio", sttOn: "Suas gravações são transcritas pelo servidor.", sttOff: "Gravação desligada: falta um serviço de transcrição.",
  ttsOn: "Os agentes falam pelo servidor de voz.", ttsOff: "Os agentes falam com a voz do navegador.", callsOn: "Chamadas de voz ligadas: cerca de US$ 0,05 por minuto.", callsOff: "Chamadas de voz: precisam da OpenAI.",
  localModel: "Modelo local", notConnected: "Não conectado", createKey: "Crie uma chave", addKey: ", coloque em {0} no arquivo .env e rode:",
  automatic: "automática", anyLanguage: "qualquer língua", feminine: "feminina", masculine: "masculina", voiceHint: "Vale para chamadas e para ouvir mensagens pelo servidor.",
  call: "Ligar", callHint: "Conversar por voz, ao vivo", calling: "Chamando…", inCall: "Em chamada", mute: "Silenciar", unmute: "Reativar microfone", muted: "Microfone desligado", hangUp: "Desligar", hangingUp: "Desligando…",
  callNeedsKey: "As chamadas usam a voz da OpenAI. Veja em Ajustes > Conexões como colocar a chave.", callFailed: "Não consegui completar a chamada.", callDropped: "A chamada caiu.", callExpired: "A chamada chegou ao tempo máximo.", callSilent: "Desliguei: ninguém falou por dois minutos.",
  saved: "Salvo.",
  correct: "Corrigir", later: "depois", live: "na hora", whenToCorrect: "Quando corrigir", dropFix: "Tirar esta correção",
  reviewNone: "Nada para rever por enquanto.", reviewOne: "Você se fez entender. Um ajuste.", reviewMany: "Você se fez entender. {0} ajustes.",
  reviewEmpty: "Converse à vontade. O que der para ajustar nas suas mensagens aparece aqui depois.",
  reviewOff: "As correções das conversas estão desligadas em Ajustes.",
  fromChat: "Da conversa ", withPeople: ", com ", and: " e ", dropCard: "Tirar da lista", reviewedBy: "Corrigido por {0}. Modelos erram: se algo parecer estranho, desconfie e tire da lista.",
  openedWords: "Palavras que você abriu", noOpenedWords: "Clique em qualquer palavra de uma conversa ou notícia para ver o verbete. Ela fica guardada aqui.",
  bringBack: "{0} pode puxar um assunto em que elas apareçam, sem avisar quais são.", backToChat: "Voltar a conversar", forget: "Esquecer “{0}”",
  whereSeen: "Onde você viu", useIt: "Use numa conversa", useItHint: "Conte alguma coisa a {0} usando esta palavra.", writeTo: "Escrever a {0}",
  corrections: "Correções das conversas", correctionsOn: "Corrigir as minhas mensagens", correctionModel: "Quem corrige",
  correctionHint: "Corrigir é mais difícil que conversar. Vale escolher aqui um modelo maior.", loading: "Carregando…", unread: "não lida",
  resize: "Arraste para mudar a largura. Dois cliques voltam ao padrão.", news: "Notícias", fromSource: "Portal", everySource: "Todos", sortBy: "Ordenar", usualOrder: "Sugerida", interestFirst: "O que mais me interessa", easyFirst: "Mais fáceis primeiro", hardFirst: "Mais difíceis primeiro", show: "Mostrar", everyState: "Todas", onlyUnread: "Não lidas", onlyRead: "Já lidas", nothingHere: "Nenhuma notícia com esses filtros.", levelFirst: "As notícias mais próximas do seu nível ({0}) têm prioridade.", refreshNews: "Atualizar", editorReading: "{0} está lendo as manchetes…", pickedFor: "{0} escolheu para você", otherHeadlines: "Outras manchetes",
  noNews: "Clique em Atualizar e {0} vai buscar as manchetes de hoje.", noPicks: "{0} não achou nada com a sua cara desta vez. As manchetes estão logo abaixo.",
  editorFailed: "{0} não conseguiu escolher.", silentSources: "Não responderam: {0}.", alreadyRead: "lida",
  level_easy: "leitura fácil", level_medium: "leitura média", level_hard: "leitura difícil", levelExplained: "Medido no texto: quão comuns são as palavras e quão longas são as frases. Compara notícias entre si, não é um nível A1–C2.",
  yourEditor: "Quem escolhe as suas notícias", youLike: "O que você gosta de ler", youAvoid: "O que deixar de fora", sources: "Fontes", noSources: "Nenhuma. Escolha em Ajustar.",
  tellEditor: "{0} ainda não sabe do que você gosta. Conte, e as escolhas ficam com a sua cara.", editEditor: "Ajustar",
  likesHint: "Ex.: ciência, cinema, política da América Latina, histórias curiosas do dia a dia", avoidsHint: "Ex.: futebol, celebridades, crimes",
  editorModelHint: "Lê só os títulos. Um modelo maior escolhe melhor e repete menos o mesmo assunto.", addSource: "Endereço de um site ou do RSS dele", add: "Adicionar", lookingForFeed: "Procurando…",
  fetchingArticle: "Buscando a matéria…", backToNews: "Voltar às notícias", smallerText: "Diminuir a letra", largerText: "Aumentar a letra", readOnSite: "Abrir em {0}", keepReading: "Continuar lendo",
  onlyExcerpt: "{0} não libera a página para leitura aqui. Este é o trecho que o próprio site publica no RSS.", noArticle: "{0} não libera o texto para leitura aqui. Dá para ler no site.",
  definitions: "Definições do dicionário", definitionsBase: "Traduzidas ({0})", definitionsWord: "Na língua da própria palavra", definitionsHint: "Na língua da palavra, tudo vem do Wikcionário daquela língua, sem modelo de IA.",
  noNative: "O Wikcionário em {0} não tem esta palavra.",
  account: "Conta", whoIsIt: "Quem vai praticar?", newAccount: "Criar conta", unnamed: "Sem nome", switchTo: "Trocar para", switchAccount: "Trocar de conta", leave: "Sair", enter: "Entrar",
  password: "Senha", passwordOptional: "Senha (opcional)", passwordHint: "Pelo menos 8 caracteres. Sem senha, a conta abre com um clique. Não há como recuperar uma senha esquecida.",
  wrongPassword: "Senha errada.", currentPassword: "Senha atual", newPassword: "Senha nova", setPassword: "Pôr senha", changePassword: "Trocar senha", removePasswordHint: "Deixe vazia para tirar a senha.",
  deleteAccount: "Apagar conta", deleteAccountSure: "Apagar esta conta com todas as pessoas, conversas, correções e palavras dela? Não dá para desfazer.",
  offline: "Sem conexão com o servidor.", invalid: "Confira os campos preenchidos.", notConfigured: "O modelo escolhido não está configurado.",
};
const EN = {
  chats: "Chats", dictionary: "Dictionary", review: "To review", tasks: "Exercises", people: "People", settings: "Settings",
  tagline: "Practise languages by chatting with a crew of agents, with a dictionary always at hand.",
  yourName: "What should they call you?", baseLanguage: "App language", learning: "What are you learning?",
  levelHint: "Choose your level in each language too.", start: "Start", starting: "Getting ready…",
  pickLanguage: "Choose at least one language.",
  noChat: "Choose a chat.", noMessages: "No messages yet. Say hi!", you: "You",
  newGroup: "New group", groupName: "Group name", groupMembers: "Who's in? (same language)", create: "Create",
  cancel: "Cancel", save: "Save", remove: "Remove", close: "Close", back: "Back",
  writeIn: "Write in {0}", replyTo: "Reply to {0}", send: "Send", record: "Speak", stop: "Stop and send", transcribing: "Transcribing…",
  noRecording: "Recording needs a transcription service. See .env.example.", micDenied: "The browser did not allow the microphone.",
  listen: "Listen", noVoice: "Your browser has no {0} voice.", replyFailed: "{0} could not answer.", retry: "Try again",
  typing: "{0} is typing", removeGroup: "Delete group", removeGroupSure: "Delete this group and its messages?",
  banter: "Talk among themselves", banterNone: "no, they only answer you", banterSome: "a little ({0} messages)", banterLots: "a lot ({0} messages)", banterMax: "all the time ({0} messages)",
  carryOn: "One more round", carryOnHint: "They carry on talking among themselves", editGroup: "Edit group",
  mentionHint: "use @name to call someone", teacher: "Teacher", colleague: "Colleague",
  search: "Search", searchWord: "Word or expression", searchPhrase: "Look up “{0}”", searching: "Looking up “{0}”…", wordNotFound: "Wiktionary does not have “{0}” in {1}.", slowHint: "A new word takes a moment.",
  recent: "Recent searches", synonyms: "Synonyms", seeAlso: "See also", wiktionary: "Source: Wiktionary",
  translatedBy: "Definitions translated by {0}, may contain mistakes.", notTranslated: "Definitions in English: the model could not translate them.", translateAgain: "Translate again",
  seeAll: "See all", reply: "Reply", dictionaryIntro: "Look up a word. Verbs come already conjugated.",
  newTask: "New exercise", withTeacher: "With", kind: "Type", topic: "Topic (optional)", propose: "Ask for an exercise", preparing: "Preparing…",
  writing: "Writing", translation: "Translation", fill_gaps: "Fill in the gaps", noTasks: "A teacher can give you writing, translation and gap exercises.",
  noTeacher: "You don't have a teacher yet. Create one in People.",
  yourAnswer: "Your answer", submit: "Hand in", correcting: "Correcting…", corrected: "Corrected text", mistakes: "What to review",
  noMistakes: "No mistakes. Well done!", toDo: "To do", score: "score {0}",
  noPeople: "Nobody here yet. Create the first person: you decide who they are, what they like and what they want with you.",
  startFrom: "Start from", fromScratch: "Scratch", goals: "Goals", instructions: "How they behave with you",
  personalityHint: "Who they are, how they talk, what they have been through", interestsHint: "cinema, chess, politics",
  goalsHint: "E.g. prepare me for a job interview; make me use the past tense more",
  instructionsHint: "E.g. correct all my mistakes; use slang; only talk about football; answer in long texts",
  newAgent: "Create person", whoYouTalkTo: "Who you talk to", talk: "Chat", name: "Name", role: "Role", language: "Language", personality: "Personality",
  interests: "Interests, separated by commas", initiative: "Writes first after", never: "never", minutes: "{0} min", hours: "{0} h",
  voice: "Voice", provider: "AI model", appDefault: "App default", model: "Model", modelDefault: "empty = {0}",
  removeAgentSure: "Remove {0}? Their direct chat and exercises will be deleted too.",
  initiativeOn: "Agents may write first", notifications: "Browser notifications", enable: "Turn on", enabled: "On",
  blocked: "Blocked in the browser's permissions", defaultModel: "Default model", providers: "Connections", ready: "Working",
  audio: "Audio", sttOn: "Your recordings are transcribed by the server.", sttOff: "Recording is off: no transcription service.",
  ttsOn: "Agents speak through the speech server.", ttsOff: "Agents speak with the browser's voice.", callsOn: "Voice calls are on: about US$0.05 a minute.", callsOff: "Voice calls need OpenAI.",
  localModel: "Local model", notConnected: "Not connected", createKey: "Create a key", addKey: ", put it in {0} in the .env file and run:",
  automatic: "automatic", anyLanguage: "any language", feminine: "feminine", masculine: "masculine", voiceHint: "Used in calls, and to listen to messages through the server.",
  call: "Call", callHint: "Talk live, by voice", calling: "Calling…", inCall: "In a call", mute: "Mute", unmute: "Unmute", muted: "Microphone off", hangUp: "Hang up", hangingUp: "Hanging up…",
  callNeedsKey: "Calls use OpenAI's voice. Settings > Connections shows how to add the key.", callFailed: "The call could not be completed.", callDropped: "The call dropped.", callExpired: "The call reached its maximum length.", callSilent: "I hung up: nobody spoke for two minutes.",
  saved: "Saved.",
  correct: "Correct", later: "later", live: "right away", whenToCorrect: "When to correct", dropFix: "Remove this correction",
  reviewNone: "Nothing to review for now.", reviewOne: "You got your point across. One fix.", reviewMany: "You got your point across. {0} fixes.",
  reviewEmpty: "Chat away. Whatever can be fixed in your messages shows up here later.",
  reviewOff: "Corrections of your chats are off in Settings.",
  fromChat: "From the chat ", withPeople: ", with ", and: " and ", dropCard: "Take off the list", reviewedBy: "Corrected by {0}. Models make mistakes: if something looks odd, doubt it and take it off the list.",
  openedWords: "Words you opened", noOpenedWords: "Click any word in a chat or in the news to see its entry. It is kept here.",
  bringBack: "{0} may bring up a subject where they appear, without saying which ones.", backToChat: "Back to chatting", forget: "Forget “{0}”",
  whereSeen: "Where you saw it", useIt: "Use it in a chat", useItHint: "Tell {0} something using this word.", writeTo: "Write to {0}",
  corrections: "Corrections of your chats", correctionsOn: "Correct my messages", correctionModel: "Who corrects",
  correctionHint: "Correcting is harder than chatting. A larger model is worth it here.", loading: "Loading…", unread: "unread",
  resize: "Drag to change the width. Double-click to reset it.", news: "News", fromSource: "Site", everySource: "All", sortBy: "Sort", usualOrder: "Suggested", interestFirst: "What interests me most", easyFirst: "Easiest first", hardFirst: "Hardest first", show: "Show", everyState: "All", onlyUnread: "Not read", onlyRead: "Already read", nothingHere: "No news with these filters.", levelFirst: "The news closest to your level ({0}) takes priority.", refreshNews: "Refresh", editorReading: "{0} is reading the headlines…", pickedFor: "{0} picked for you", otherHeadlines: "Other headlines",
  noNews: "Click Refresh and {0} will fetch today's headlines.", noPicks: "{0} found nothing for you this time. The headlines are right below.",
  editorFailed: "{0} could not choose.", silentSources: "No answer from: {0}.", alreadyRead: "read",
  level_easy: "easy read", level_medium: "medium read", level_hard: "hard read", levelExplained: "Measured on the text: how common its words are and how long its sentences. It compares news with other news, it is not an A1–C2 level.",
  yourEditor: "Who picks your news", youLike: "What you like to read", youAvoid: "What to leave out", sources: "Sources", noSources: "None. Choose some in Adjust.",
  tellEditor: "{0} does not know what you like yet. Say it, and the choices will suit you.", editEditor: "Adjust",
  likesHint: "E.g. science, cinema, Latin American politics, curious everyday stories", avoidsHint: "E.g. football, celebrities, crime",
  editorModelHint: "It reads only the headlines. A larger model chooses better and repeats subjects less.", addSource: "Address of a site or of its RSS feed", add: "Add", lookingForFeed: "Looking…",
  fetchingArticle: "Fetching the article…", backToNews: "Back to the news", smallerText: "Smaller text", largerText: "Larger text", readOnSite: "Open at {0}", keepReading: "Keep reading",
  onlyExcerpt: "{0} does not let its page be read here. This is the part that the site itself publishes in its RSS feed.", noArticle: "{0} does not let its text be read here. You can read it on the site.",
  definitions: "Dictionary definitions", definitionsBase: "Translated ({0})", definitionsWord: "In the language of the word itself", definitionsHint: "In the language of the word, everything comes from that language's Wiktionary, with no AI model.",
  noNative: "The Wiktionary in {0} does not have this word.",
  account: "Account", whoIsIt: "Who is practising?", newAccount: "Create account", unnamed: "No name", switchTo: "Switch to", switchAccount: "Switch account", leave: "Sign out", enter: "Enter",
  password: "Password", passwordOptional: "Password (optional)", passwordHint: "At least 8 characters. Without one, the account opens with a click. A forgotten password cannot be recovered.",
  wrongPassword: "Wrong password.", currentPassword: "Current password", newPassword: "New password", setPassword: "Set password", changePassword: "Change password", removePasswordHint: "Leave empty to remove the password.",
  deleteAccount: "Delete account", deleteAccountSure: "Delete this account with all its people, chats, corrections and words? This cannot be undone.",
  offline: "No connection to the server.", invalid: "Check the fields.", notConfigured: "The chosen model is not configured.",
};

export const LANGUAGES = ["ru", "pl", "fr", "it", "es", "en", "pt-BR"];
export const BASE_LANGUAGES = ["pt-BR", "en"];
export const LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"];

let current = navigator.language.startsWith("pt") ? "pt-BR" : "en";
export const baseLanguage = () => current;
export function setBaseLanguage(code) {
  current = code;
  document.documentElement.lang = code;
}
export const t = (key, ...values) =>
  (current === "en" ? EN : PT)[key].replace(/\{(\d)\}/g, (_, i) => values[i]);
export function languageName(code) {
  const name = new Intl.DisplayNames([current], { type: "language" }).of(code === "pt-BR" ? "pt" : code);
  return name;
}
export const clock = (iso) => new Date(iso).toLocaleTimeString(current, { hour: "2-digit", minute: "2-digit" });
export function when(iso) {
  const date = new Date(iso);
  return date.toDateString() === new Date().toDateString()
    ? clock(iso)
    : date.toLocaleDateString(current, { day: "2-digit", month: "2-digit" });
}
/** The day and the time. The year, only when it is another one. */
export function dayAndTime(iso) {
  const date = new Date(iso);
  const year = date.getFullYear() === new Date().getFullYear() ? undefined : "numeric";
  return date.toLocaleString(current, { day: "numeric", month: "short", year, hour: "2-digit", minute: "2-digit" });
}
