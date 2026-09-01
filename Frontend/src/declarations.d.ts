/**
 * Fichier de déclarations TypeScript pour les modules globaux
 * 
 * Ce fichier permet à TypeScript de comprendre comment traiter les imports
 * de fichiers qui ne sont pas nativement TypeScript (CSS, images, etc.)
 * 
 * Sans ces déclarations, TypeScript générerait des erreurs lors de l'import
 * de ces fichiers dans les composants React.
 * 
 * @author CamerFlowVideo Team
 * @version 1.0.0
 */

// Déclaration pour les fichiers CSS modules et styles globaux
// Permet d'importer des fichiers CSS et d'utiliser leurs classes
declare module "*.css" {
  const content: { [className: string]: string };
  export default content;
}

// Déclaration pour les fichiers SVG (icônes, illustrations)
// Permet d'importer des SVG comme des composants React ou des URLs
declare module "*.svg" {
  const content: any;
  export default content;
}

// Déclaration pour les fichiers PNG (images, captures d'écran)
// Permet d'importer des PNG pour les utiliser dans les balises <img>
declare module "*.png" {
  const content: any;
  export default content;
}

// Déclaration pour les fichiers JPG/JPEG (photos, images)
// Permet d'importer des JPG pour les utiliser dans les balises <img>
declare module "*.jpg" {
  const content: any;
  export default content;
}
