/* Spelling slips that turn up in resumes, with their fixes. Runs in the browser, so nothing is sent anywhere.
 *
 * Why it exists: in a field experiment with about 481,000 job seekers, help with spelling and grammar on the
 * resume led to 8% more hires (Wiles, Munyikwa and Horton, NBER 30886). See docs/ux-research.md.
 *
 * A short list of certain mistakes, not a dictionary: names, places and trade words must never be flagged.
 * British and American spellings are both right. Tests: offline/test/review.test.js
 */
(function (root) {
  "use strict";

  // wrong:right. Keep it to words that are never correct:
  // not "manger", "latex" (gloves) or "costumers", which are sometimes right.
  var LIST = "accomodate:accommodate accomodation:accommodation accross:across accomplishements:accomplishments achive:achieve " +
    "acheive:achieve acheived:achieved acheivement:achievement acheivements:achievements achived:achieved achivement:achievement " +
    "achivements:achievements acquird:acquired adress:address adressed:addressed adminstration:administration " +
    "administation:administration adminstrative:administrative adminstered:administered agressive:aggressive alot:a_lot " +
    "analize:analyse analized:analysed anaylsis:analysis analsis:analysis anlysis:analysis analyist:analyst analyis:analysis anually:annually " +
    "apllication:application aplication:application applicaton:application appropiate:appropriate aquired:acquired " +
    "assesment:assessment assesments:assessments assistence:assistance assited:assisted attatched:attached attendence:attendance " +
    "availible:available avaliable:available avalable:available bachalor:bachelor bachelers:bachelor's batchelor:bachelor " +
    "becuase:because beggining:beginning begining:beginning beleive:believe benifit:benefit benifits:benefits budjet:budget buisness:business " +
    "bussiness:business busines:business calender:calendar catagory:category catagories:categories certifcate:certificate certficate:certificate " +
    "certificat:certificate certifed:certified challange:challenge challanges:challenges challanging:challenging cheif:chief " +
    "collabarated:collaborated colaborated:collaborated colaboration:collaboration collaberated:collaborated collegue:colleague collegues:colleagues colleage:colleague " +
    "comittee:committee commitee:committee commited:committed comitted:committed committment:commitment " +
    "communciation:communication comunication:communication communcation:communication communicaton:communication communicatin:communication " +
    "compatability:compatibility competant:competent competative:competitive competion:competition completly:completely " +
    "comprehesive:comprehensive concious:conscious conferance:conference consistant:consistent consistantly:consistently " +
    "consultent:consultant contineous:continuous continous:continuous continously:continuously cordinate:coordinate cordinated:coordinated " +
    "cordinator:coordinator coordiantor:coordinator corporatation:corporation critisism:criticism curiculum:curriculum curriculam:curriculum " +
    "custmer:customer custumer:customer cutomer:customer databse:database databses:databases dedcated:dedicated decison:decision " +
    "definately:definitely delievered:delivered delivared:delivered desgin:design desgined:designed " +
    "desinged:designed desiged:designed detial:detail detials:details develope:develop develped:developed developement:development devlopment:development " +
    "developped:developed devloped:developed devloper:developer diffrent:different diffcult:difficult diciplined:disciplined dicipline:discipline " +
    "disapline:discipline documention:documentation docuemnt:document documentaion:documentation efficency:efficiency effeciency:efficiency " +
    "effecient:efficient eficient:efficient effeciently:efficiently electical:electrical embarass:embarrass " +
    "employement:employment enginer:engineer enginering:engineering engeneer:engineer engeneering:engineering enviroment:environment " +
    "enviromental:environmental environement:environment equiptment:equipment equipement:equipment establised:established excecuted:executed " +
    "excellant:excellent excelent:excellent excercise:exercise existance:existence exellent:excellent expereince:experience " +
    "experiance:experience experianced:experienced experince:experience experinced:experienced expierence:experience expirience:experience experence:experience " +
    "explaination:explanation familar:familiar familier:familiar finacial:financial finanical:financial finace:finance fluant:fluent flexable:flexible forcast:forecast " +
    "foriegn:foreign fourty:forty goverment:government govenment:government grammer:grammar gradute:graduate gratuated:graduated guidence:guidance " +
    "hardwroking:hardworking hierachy:hierarchy hygene:hygiene immediatly:immediately implemantation:implementation implementaion:implementation implimented:implemented " +
    "impliment:implement implementated:implemented improvment:improvement improvments:improvements improvd:improved inovative:innovative innovatve:innovative incharge:in_charge " +
    "increse:increase incresed:increased independant:independent independantly:independently indepedent:independent infomation:information " +
    "informaton:information infrastucture:infrastructure intergrated:integrated intergration:integration intership:internship intrest:interest intrested:interested " +
    "intrests:interests intrepersonal:interpersonal interpersonel:interpersonal inventry:inventory judgeing:judging knowlege:knowledge knowlegde:knowledge " +
    "knowledgable:knowledgeable labratory:laboratory laboratary:laboratory langauge:language langauges:languages languange:language leadersihp:leadership leadrship:leadership " +
    "liason:liaison liasion:liaison liased:liaised libary:library maintainance:maintenance maintenence:maintenance maintanance:maintenance " +
    "maintaned:maintained maintaing:maintaining managment:management mangement:management mangament:management managemnt:management maneger:manager " +
    "manufactoring:manufacturing manufaturing:manufacturing marketting:marketing mathmatics:mathematics " +
    "meetting:meeting mentering:mentoring millenium:millennium minumum:minimum monitered:monitored monitering:monitoring morgage:mortgage motivted:motivated " +
    "neccessary:necessary necessery:necessary necesary:necessary negociated:negotiated negotation:negotiation noticable:noticeable objetive:objective objectve:objective " +
    "occassion:occasion occassionally:occasionally occured:occurred occurence:occurrence offical:official oppurtunity:opportunity opportunites:opportunities oportunity:opportunity " +
    "oppertunity:opportunity opperations:operations operatons:operations optimzed:optimized orginized:organized orgnization:organization organisaton:organisation organzation:organization orginization:organization orgainized:organized " +
    "paralell:parallel paticipated:participated particpated:participated participted:participated partcipated:participated pateint:patient pateints:patients " +
    "performace:performance performence:performance performnace:performance permanant:permanent persistant:persistent personel:personnel personell:personnel " +
    "persue:pursue persuing:pursuing postion:position potental:potential practicle:practical prefered:preferred " +
    "preperation:preparation prepard:prepared presance:presence presantation:presentation presentaion:presentation privelege:privilege privilage:privilege " +
    "proccess:process procceses:processes proceedure:procedure proceedures:procedures procurment:procurement producton:production profesional:professional " +
    "proffesional:professional professinal:professional professionaly:professionally proffesor:professor proffessor:professor proficent:proficient proficiant:proficient proficency:proficiency profficient:proficient " +
    "programing:programming programer:programmer progam:program progams:programs prograom:program projectes:projects promotted:promoted pronounciation:pronunciation psycology:psychology publically:publicly " +
    "purchsing:purchasing qualifed:qualified qualificaton:qualification qualifcation:qualification quanity:quantity quaterly:quarterly questionaire:questionnaire recieve:receive " +
    "recieved:received recieving:receiving reciept:receipt recomend:recommend recomended:recommended recomendation:recommendation reccomend:recommend reccommended:recommended recruting:recruiting recuritment:recruitment recuiter:recruiter " +
    "refered:referred referance:reference referances:references relevent:relevant relavant:relevant relaible:reliable reliablity:reliability repetative:repetitive repersentative:representative representitive:representative represenative:representative " +
    "reponsible:responsible responsable:responsible responsibilty:responsibility responsiblity:responsibility responsibilites:responsibilities responsibilies:responsibilities reponsibilities:responsibilities resposible:responsible resturant:restaurant restaraunt:restaurant " +
    "reserch:research reserach:research reseach:research reserched:researched revelant:relevant retreive:retrieve retreived:retrieved saftey:safety satisfication:satisfaction satifaction:satisfaction scedule:schedule schedual:schedule scheduel:schedule " +
    "secratary:secretary secretery:secretary seperate:separate seperated:separated seperately:separately sucess:success succes:success sucessful:successful succesful:successful successfull:successful " +
    "successfuly:successfully succesfully:successfully sucessfully:successfully sofware:software softwares:software softwear:software solutons:solutions speach:speech specalist:specialist specialy:specially specifc:specific " +
    "staregy:strategy stategy:strategy stratagy:strategy strategys:strategies stategic:strategic strenght:strength strenghts:strengths strenthened:strengthened stricly:strictly studing:studying " +
    "superviser:supervisor supervisior:supervisor supervized:supervised suport:support suported:supported supress:suppress surpased:surpassed surveilance:surveillance " +
    "teh:the techical:technical technicial:technical technicans:technicians techniqes:techniques technolgy:technology tecnology:technology tehcnical:technical temporay:temporary " +
    "thier:their throughly:thoroughly togather:together tommorow:tomorrow tommorrow:tomorrow tranined:trained traning:training trainning:training " +
    "transfered:transferred transfering:transferring troubleshooted:troubleshot truely:truly tution:tuition unforseen:unforeseen univercity:university universty:university univeristy:university " +
    "untill:until usefull:useful utlized:utilized utilze:utilize vaild:valid varity:variety vehical:vehicle verison:version visable:visible volenteer:volunteer volenteered:volunteered volunter:volunteer voluteer:volunteer " +
    "warehosue:warehouse wich:which writting:writing writen:written yeild:yield " +
    // names people mistype in a skills list
    "javascript:JavaScript typescript:TypeScript github:GitHub gitlab:GitLab linkedin:LinkedIn mysql:MySQL postgresql:PostgreSQL powerpoint:PowerPoint youtube:YouTube wordpress:WordPress " +
    "autocad:AutoCAD matlab:MATLAB tensorflow:TensorFlow pytorch:PyTorch mongodb:MongoDB nodejs:Node.js photosop:Photoshop phyton:Python pyhton:Python exel:Excel";

  var FIX = {};
  LIST.split(/\s+/).forEach(function (pair) {
    var at = pair.indexOf(":");
    FIX[pair.slice(0, at)] = pair.slice(at + 1).replace("_", " ");
  });
  var DOUBLE_OK = { had: 1, that: 1, very: 1 };

  function cased(wrong, right) {
    if (/[A-Z]/.test(right.slice(0, 1))) return right;                    // a name: always its own way
    if (wrong.length > 1 && wrong === wrong.toUpperCase()) return right.toUpperCase();
    if (/^[A-Z]/.test(wrong)) return right.charAt(0).toUpperCase() + right.slice(1);
    return right;
  }

  /* [{at, bad, good}] for one piece of text, in order. */
  function slips(text) {
    text = String(text || "");
    var out = [], m;
    var word = /[A-Za-z][A-Za-z']*/g;
    while ((m = word.exec(text))) {
      var w = m[0], good = FIX[w.toLowerCase()];
      if (!Object.prototype.hasOwnProperty.call(FIX, w.toLowerCase())) continue;
      // Leave web addresses, file names and handles alone: github.com/you, @latex, my_github
      var before = text.charAt(m.index - 1), after = text.slice(m.index + w.length, m.index + w.length + 2);
      if (/[@/._\\-]/.test(before) || /^[@/_\\]|^\.[a-z]/i.test(after)) continue;
      good = cased(w, good);
      if (good !== w) out.push({ at: m.index, bad: w, good: good });
    }
    var twice = /\b([A-Za-z]{2,})(\s+)(\1)\b/g;
    while ((m = twice.exec(text))) {
      if (!DOUBLE_OK[m[1].toLowerCase()] && m[1] === m[1].toLowerCase()) out.push({ at: m.index, bad: m[0], good: m[1] });
    }
    var gap = /([A-Za-z0-9)]) +([,;])(?=\s|$)/g;                          // "SQL , Python"
    while ((m = gap.exec(text))) out.push({ at: m.index, bad: m[0], good: m[1] + m[2] });
    var tight = /([a-z]{2,}),([A-Za-z]{2,})/g;                             // "sales,marketing"
    while ((m = tight.exec(text))) out.push({ at: m.index, bad: m[0], good: m[1] + ", " + m[2] });
    var me = /(^|\s)i(?=\s(?:am|was|have|had|led|did|made|built|worked|managed|developed|created|helped)\b)/g;
    while ((m = me.exec(text))) out.push({ at: m.index, bad: m[0], good: m[1] + "I" });
    return out.sort(function (a, b) { return a.at - b.at; })
      .filter(function (s, i, all) { return !i || s.at >= all[i - 1].at + all[i - 1].bad.length; });
  }

  function correct(text) {
    text = String(text || "");
    slips(text).reverse().forEach(function (s) { text = text.slice(0, s.at) + s.good + text.slice(s.at + s.bad.length); });
    return text;
  }

  var api = { slips: slips, correct: correct };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.seamlineSpelling = api;
})(this);
