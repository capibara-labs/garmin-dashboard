package com.ahilallevas.app

import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialProviderConfigurationException
import androidx.credentials.exceptions.NoCredentialException
import java.io.IOException
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SignInReportTest {
    @Test fun readsOnlyTheBracketNumber() {
        assertEquals(16, SignInReport.codeOf("[16] Account reauth failed."))
        assertNull(SignInReport.codeOf("activity is cancelled by the user."))
        assertNull(SignInReport.codeOf("failed [16]"))
        assertNull(SignInReport.codeOf("[123456] too long"))
        assertNull(SignInReport.codeOf(null))
    }

    @Test fun mapsExceptionsToHardCodedCauses() {
        assertEquals(GoogleResultado.Cancelado(16), GoogleLogin.resultadoDe(GetCredentialCancellationException("[16] x")))
        assertEquals("cancelled", GoogleResultado.Cancelado().cause)
        assertEquals(GoogleResultado.Falla("NoCredentialException"), GoogleLogin.resultadoDe(NoCredentialException("none")))
        assertEquals(
            GoogleResultado.Falla("GetCredentialProviderConfigurationException", 10),
            GoogleLogin.resultadoDe(GetCredentialProviderConfigurationException("[10] x")),
        )
        assertEquals(GoogleResultado.Falla("IllegalStateException"), GoogleLogin.resultadoDe(IllegalStateException("a@b.com")))
        assertEquals(GoogleResultado.Falla("UnexpectedException"), GoogleLogin.resultadoDe(IOException("x")))
    }

    @Test fun mapsServerResultsAndKeepsTheEmailFlowNarrow() {
        assertNull(SignInReport.causeOf(Resultado.Ok(Unit)))
        assertEquals("invalid", SignInReport.causeOf(Resultado.Invalido))
        assertEquals("limit", SignInReport.causeOf(Resultado.Limite))
        assertEquals("offline", SignInReport.causeOf(Resultado.Red))
        assertEquals("timeout", SignInReport.emailCauseOf(Resultado.Tiempo))
        assertEquals("server", SignInReport.emailCauseOf(Resultado.Servidor))
        assertNull(SignInReport.emailCauseOf(Resultado.Invalido))
        assertNull(SignInReport.emailCauseOf(Resultado.Red))
        assertNull(SignInReport.emailCauseOf(Resultado.Limite))
    }

    @Test fun cancelledShowsItsOwnMessage() {
        assertEquals(Falla.GOOGLE_CANCELADO, fallaDeProveedor(GoogleResultado.Cancelado()))
        assertEquals(Falla.GOOGLE, fallaDeProveedor(GoogleResultado.Falla("NoCredentialException")))
        assertNull(fallaDeProveedor(GoogleResultado.Token("t")))
    }

    @Test fun countsInARowPerMethod() {
        val a = SignInAttempts()
        assertEquals(1, a.fail(SignInMethod.GOOGLE))
        assertEquals(2, a.fail(SignInMethod.GOOGLE))
        assertEquals(1, a.fail(SignInMethod.EMAIL))
        a.succeed(SignInMethod.GOOGLE)
        assertEquals(1, a.fail(SignInMethod.GOOGLE))
        repeat(30) { a.fail(SignInMethod.EMAIL) }
        assertEquals(20, a.fail(SignInMethod.EMAIL))
    }

    @Test fun postsTheContractBody() {
        var call = ""
        var body = ""
        val api = ApiApp("https://ahilallevas.com/", { method, url, b -> call = "$method $url"; body = b!!; RespuestaHttp(204, "") })
        api.reportFailure(SignInReport(SignInMethod.GOOGLE, SignInStep.PROVIDER, "cancelled", 16, 2, "1.1.0"))
        assertEquals("POST https://ahilallevas.com/api/app/fallo", call)
        val j = JSONObject(body)
        assertEquals(
            mapOf<String, Any>("plataforma" to "android", "metodo" to "google", "paso" to "proveedor", "causa" to "cancelled", "codigo" to 16, "intento" to 2, "app" to "1.1.0"),
            j.keys().asSequence().toList().associateWith { j.get(it) },
        )
        println("SAMPLE $body")
        api.reportFailure(SignInReport(SignInMethod.EMAIL, SignInStep.SERVER, "timeout", null, 1, "dev"))
        assertEquals(setOf("plataforma", "metodo", "paso", "causa", "intento"), JSONObject(body).keys().asSequence().toSet())
    }

    @Test fun aFailedReportIsSwallowed() {
        ApiApp("https://ahilallevas.com", { _, _, _ -> throw IOException("offline") })
            .reportFailure(SignInReport(SignInMethod.GOOGLE, SignInStep.NONCE, "offline", null, 1, null))
    }
}
