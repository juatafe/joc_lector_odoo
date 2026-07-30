# Joc Lector 1.0.0 — resum executiu

Joc Lector és una aplicació educativa gratuïta orientada a centres, professorat i alumnat per gestionar un passaport lector: registrar lectures, redactar ressenyes, revisar-les docenment, assignar punts i participar en reptes. Pretén donar continuïtat i visibilitat a l’hàbit lector sense exigir a l’alumnat un correu o una identitat digital.

Ha sigut concebut i desenvolupat principalment per **Juan Bautista Talens Felis**, professor de Sistemes i Aplicacions Informàtiques al servici de la Generalitat Valenciana, doctor per la Universitat Politècnica de València, professor associat de la UPV i docent vinculat al MUPES de l’EPSG. Naix d’una iniciativa personal i, segons la informació disponible, no respon a un encàrrec específic ni a un projecte d’investigació finançat.

El sistema diferencia centre, administració TIC, professorat, classes i alumnat. L’alumnat usa un codi individual i un pseudònim lector; la correspondència amb la identitat real queda separada i sota control educatiu. Les ressenyes són privades per defecte i només poden publicar-se després de revisió i autorització docent, sense mostrar pseudònim, centre o classe. No hi ha publicitat.

La proposta combina una aplicació Flutter amb un backend Odoo 16 i PostgreSQL comunicats per HTTPS. Aquesta arquitectura permet gestió per rols, validació docent, passaport portable, reptes configurables i un catàleg de ressenyes anonimitzades. La privacitat per disseny es basa en minimització, pseudonimització, separació de dades, tokens protegits i controls de publicació. La investigació formal, la càrrega d’evidències i l’API antiga estan desactivades. Els recomptes bibliogràfics agregats són opcionals per centre i estan desactivats per defecte.

La versió funcional 1.0.0 està en **desenvolupament i validació externa**. Encara no s’ha iniciat un servici ordinari amb alumnat real ni s’ha validat per a ús general als centres públics. Joc Lector no és, actualment, una aplicació oficial, patrocinada o avalada per la Universitat Politècnica de València ni per la Generalitat Valenciana.

Durant la fase de desenvolupament i proves s’ha utilitzat un servidor personal connectat a infraestructura de xarxa de la Universitat Politècnica de València amb autorització tècnica per a eixa finalitat. El domini i els servicis de correu han sigut assumits personalment. Aquest entorn és de proves; una futura migració a infraestructura externa exigiria definir allotjament, contractes, seguretat, protecció de dades, sostenibilitat i governança abans d’oferir un servici ordinari.

L’objectiu futur és validar pedagògicament i tècnicament la ferramenta i explorar una transferència responsable als centres públics, mantenint el caràcter gratuït. Abans cal resoldre titularitat i llicència, acreditar recursos gràfics, completar la revisió jurídica, formalitzar el registre si escau i obtindre les validacions institucionals necessàries.
