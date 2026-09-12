/**
 * Télécharge une ressource dans un fichier au lieu de la laisser s'ouvrir
 * dans le lecteur natif du navigateur.
 */
export async function downloadUrl(
    url: string,
    filename: string,
    headers?: Record<string, string>,
): Promise<void> {
    // Une URL présignée MinIO contient déjà sa propre authentification dans
    // les paramètres X-Amz-*. Ajouter Authorization provoquerait une erreur
    // « request has multiple authentication types ».
    let requestHeaders = headers;
    try {
        const parsedUrl = new URL(url, window.location.origin);
        const isPresignedUrl = (
            parsedUrl.searchParams.has('X-Amz-Algorithm')
            || parsedUrl.searchParams.has('X-Amz-Signature')
            || parsedUrl.searchParams.has('AWSAccessKeyId')
            || parsedUrl.searchParams.has('Signature')
        );
        if (isPresignedUrl) {
            requestHeaders = undefined;
        }
    } catch {
        // Laisser fetch gérer les URL relatives ou atypiques.
    }

    const response = await fetch(url, { headers: requestHeaders });
    if (!response.ok) {
        const detail = await response.text().catch(() => '');
        throw new Error(
            `Erreur HTTP ${response.status}${detail ? `: ${detail}` : ''}`,
        );
    }

    const blob = await response.blob();
    const objectUrl = window.URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = objectUrl;
    anchor.download = filename;
    anchor.rel = 'noopener';
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => window.URL.revokeObjectURL(objectUrl), 0);
}

export function bearerHeaders(): Record<string, string> | undefined {
    const token = localStorage.getItem('token');
    return token ? { Authorization: `Bearer ${token}` } : undefined;
}
