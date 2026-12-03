-- 02_referentiels.sql : 19 pays, 10 cultures, 19 correspondances ministère -> FAO (ULTRAPLAN P3)
USE dw_pluie;
DELETE FROM ref.produit_ministere; DELETE FROM ref.culture; DELETE FROM ref.pays;
INSERT INTO ref.pays VALUES
(143,'MAR',N'Maroc',N'Morocco',N'Maghreb'),(4,'DZA',N'Algérie',N'Algeria',N'Maghreb'),
(222,'TUN',N'Tunisie',N'Tunisia',N'Maghreb'),(124,'LBY',N'Libye',N'Libya',N'Maghreb'),
(59,'EGY',N'Égypte',N'Egypt',N'Machrek'),(203,'ESP',N'Espagne',N'Spain',N'Europe du Sud'),
(174,'PRT',N'Portugal',N'Portugal',N'Europe du Sud'),(68,'FRA',N'France',N'France',N'Europe du Sud'),
(106,'ITA',N'Italie',N'Italy',N'Europe du Sud'),(84,'GRC',N'Grèce',N'Greece',N'Europe du Sud'),
(50,'CYP',N'Chypre',N'Cyprus',N'Europe du Sud'),(223,'TUR',N'Türkiye',N'Türkiye',N'Moyen-Orient'),
(212,'SYR',N'Syrie',N'Syrian Arab Republic',N'Moyen-Orient'),(121,'LBN',N'Liban',N'Lebanon',N'Moyen-Orient'),
(105,'ISR',N'Israël',N'Israel',N'Moyen-Orient'),(112,'JOR',N'Jordanie',N'Jordan',N'Moyen-Orient'),
(103,'IRQ',N'Irak',N'Iraq',N'Moyen-Orient'),(102,'IRN',N'Iran',N'Iran (Islamic Republic of)',N'Moyen-Orient'),
(194,'SAU',N'Arabie saoudite',N'Saudi Arabia',N'Moyen-Orient');

INSERT INTO ref.culture VALUES
(15,N'Wheat',N'Blé',N'Céréales'),(44,N'Barley',N'Orge',N'Céréales'),(56,N'Maize (corn)',N'Maïs',N'Céréales'),
(116,N'Potatoes',N'Pommes de terre',N'Maraîchage'),(388,N'Tomatoes',N'Tomates',N'Maraîchage'),
(260,N'Olives',N'Olives',N'Arboriculture'),(490,N'Oranges',N'Oranges',N'Agrumes'),
(560,N'Grapes',N'Raisins',N'Arboriculture'),(577,N'Dates',N'Dattes',N'Arboriculture'),
(221,N'Almonds, in shell',N'Amandes',N'Arboriculture');

-- N:1 : plusieurs produits du ministère -> une culture FAO
INSERT INTO ref.produit_ministere VALUES
(N'Blé dur',15),(N'Blé tendre',15),(N'Orge',44),(N'Mais',56),(N'Pomme de terre',116),
(N'Tomate',388),(N'Olivier',260),(N'Raisin de table',560),(N'Raisin de cuve',560),
(N'Palmier dattier',577),(N'Amandier',221),
(N'Orange_Autres',490),(N'Orange_Maroc late',490),(N'Orange_Navel',490),(N'Orange_Navel lane late',490),
(N'Orange_Navel late',490),(N'Orange_Navelina',490),(N'Orange_Salustiana',490),(N'Orange_Washignton sanguine',490);
SELECT (SELECT COUNT(*) FROM ref.pays) AS pays_19, (SELECT COUNT(*) FROM ref.culture) AS cultures_10, (SELECT COUNT(*) FROM ref.produit_ministere) AS correspondances_19;
