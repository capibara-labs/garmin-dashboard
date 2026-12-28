package com.ahilallevas.app

import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.credentials.exceptions.GetCredentialInterruptedException
import androidx.credentials.exceptions.GetCredentialProviderConfigurationException
import androidx.credentials.exceptions.GetCredentialUnknownException
import androidx.credentials.exceptions.GetCredentialUnsupportedException
import androidx.credentials.exceptions.NoCredentialException
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import com.google.android.libraries.identity.googleid.GoogleIdTokenParsingException
import kotlin.coroutines.cancellation.CancellationException

object GoogleLogin {
    /** `context` debe ser la Activity (Credential Manager muestra su hoja encima). */
    suspend fun pedirToken(context: Context, clientIdWeb: String, nonce: String): GoogleResultado {
        return try {
            val opcion = GetSignInWithGoogleOption.Builder(clientIdWeb).setNonce(nonce).build()
            val pedido = GetCredentialRequest.Builder().addCredentialOption(opcion).build()
            val cred = CredentialManager.create(context).getCredential(context, pedido).credential
            if (cred is CustomCredential && cred.type == GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL) {
                GoogleResultado.Token(GoogleIdTokenCredential.createFrom(cred.data).idToken)
            } else {
                GoogleResultado.Falla("UnexpectedCredential")
            }
        } catch (e: CancellationException) {
            throw e   // the coroutine was cancelled, not the sign-in
        } catch (e: Exception) {
            resultadoDe(e)
        }
    }

    /** Only the hard-coded class name and the bracket number of the message leave this function. */
    internal fun resultadoDe(e: Exception): GoogleResultado {
        val code = SignInReport.codeOf(if (e is GetCredentialException) e.errorMessage else e.message)
        if (e is GetCredentialCancellationException) return GoogleResultado.Cancelado(code)
        val cause = when (e) {
            is NoCredentialException -> "NoCredentialException"
            is GetCredentialProviderConfigurationException -> "GetCredentialProviderConfigurationException"
            is GetCredentialInterruptedException -> "GetCredentialInterruptedException"
            is GetCredentialUnsupportedException -> "GetCredentialUnsupportedException"
            is GetCredentialUnknownException -> "GetCredentialUnknownException"
            is GetCredentialException -> "GetCredentialException"
            is GoogleIdTokenParsingException -> "GoogleIdTokenParsingException"
            is SecurityException -> "SecurityException"
            is IllegalStateException -> "IllegalStateException"
            is IllegalArgumentException -> "IllegalArgumentException"
            is NullPointerException -> "NullPointerException"
            else -> "UnexpectedException"
        }
        return GoogleResultado.Falla(cause, code)
    }
}
